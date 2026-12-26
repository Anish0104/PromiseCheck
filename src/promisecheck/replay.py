"""Replay the order changes of a chat and rebuild the records before and after it."""

import enum
import json
import sys
import types
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from promisecheck.data import TAU2, Chat

ORDER_CHANGES = (
    "cancel_pending_order",
    "return_delivered_order_items",
    "exchange_delivered_order_items",
    "modify_pending_order_items",
    "modify_pending_order_address",
    "modify_pending_order_payment",
    "modify_user_address",
)


class ReplayError(RuntimeError):
    """The replay does not match what the chat recorded."""


@cache
def retail_code(tau2: Path = TAU2) -> tuple[Any, Any]:
    """Load the real retail tools without `import tau2`, which pulls in voice code.

    tools.py and data_model.py run unchanged. The parts of tau2 they import only for
    file paths, tool descriptions and logging are replaced with small stand-ins.
    """
    src = tau2 / "src/tau2"

    def package(name: str, path: Path) -> None:
        module = types.ModuleType(name)
        module.__path__ = [str(path)]
        sys.modules[name] = module

    def stand_in(name: str, **names: Any) -> None:
        module = types.ModuleType(name)
        module.__dict__.update(names)
        sys.modules[name] = module

    class DB(BaseModel):
        pass

    class ToolKitBase:
        def __init__(self, db: Any) -> None:
            self.db = db

    package("tau2", src)
    package("tau2.domains", src / "domains")
    package("tau2.domains.retail", src / "domains/retail")
    package("tau2.environment", src / "environment")
    package("tau2.utils", src / "utils")
    stand_in("tau2.domains.retail.utils", RETAIL_DB_PATH=None)
    stand_in("tau2.environment.db", DB=DB)
    stand_in("tau2.environment.tool", Tool=object)
    stand_in(
        "tau2.environment.regional", DomainRegionalSettings=object, describe_regional_tool=None
    )
    stand_in(
        "tau2.environment.toolkit",
        ToolKitBase=ToolKitBase,
        ToolType=enum.Enum("ToolType", "READ WRITE THINK GENERIC"),
        is_tool=lambda *args, **kwargs: lambda function: function,
    )
    from tau2.domains.retail.data_model import RetailDB
    from tau2.domains.retail.tools import RetailTools

    return RetailDB, RetailTools


@dataclass
class Change:
    """One call to an order-change tool, as recorded in the chat."""

    tool: str
    args: dict
    ok: bool
    recorded: str = field(repr=False)
    source_bug: bool = False

    @property
    def target(self) -> str:
        return self.args.get("order_id") or self.args["user_id"]


@dataclass
class ChatRecord:
    """The records around one chat. `before` and `after` are None if there is no customer."""

    chat_id: str
    task: str
    split: str
    customer: str | None
    found_by_search: bool
    before: dict | None
    after: dict | None
    changes: list[Change]
    looked_again: bool

    @property
    def done(self) -> list[Change]:
        return [c for c in self.changes if c.ok]

    @property
    def source_bug(self) -> bool:
        return any(c.source_bug for c in self.changes)

    @property
    def same_record_twice(self) -> bool:
        return len({c.target for c in self.done}) < len(self.done)


class Store:
    """The starting database. Every session gets fresh copies of one customer's records."""

    def __init__(self, raw: dict, tau2: Path = TAU2) -> None:
        self._db_class, self._tools_class = retail_code(tau2)
        self.base = self._db_class.model_validate(raw)

    def session(self, customer: str, targets: list[str] = ()) -> Any:
        """Tools over fresh copies of the customer's records and any other named record."""
        users = {customer}
        orders = set(self.base.users[customer].orders)
        for target in targets:
            if target in self.base.orders:
                orders.add(target)
                users.add(self.base.orders[target].user_id)
            elif target in self.base.users:
                users.add(target)
        return self._tools_class(
            self._db_class.model_construct(
                products=self.base.products,  # never changed by any tool
                users={u: self.base.users[u].model_copy(deep=True) for u in sorted(users)},
                orders={o: self.base.orders[o].model_copy(deep=True) for o in sorted(orders)},
            )
        )


def snapshot(tools: Any, customer: str) -> dict:
    """The customer's profile and all their orders, as plain data."""
    user = tools.db.users[customer]
    return {
        "user": user.model_dump(),
        "orders": {o: tools.db.orders[o].model_dump() for o in user.orders},
    }


def apply(tools: Any, change: Change) -> Any:
    return getattr(tools, change.tool)(**change.args)


def tool_calls(chat: Chat) -> list[tuple[str, dict, dict]]:
    """Every tool call in order, as (name, arguments, result message)."""
    results = {m["id"]: m for m in chat.messages if m["role"] == "tool"}
    calls = []
    for message in chat.messages:
        for call in message.get("tool_calls") or []:
            if call["id"] not in results:
                raise ReplayError(f"chat {chat.id}: a tool call has no result")
            calls.append((call["name"], call["arguments"], results[call["id"]]))
    return calls


def customers_seen(chat: Chat) -> tuple[set[str], set[str]]:
    """Customers found by a find-user call, and customers whose profile was opened."""
    found, opened = set(), set()
    for name, args, result in tool_calls(chat):
        if result["error"]:
            continue
        if name.startswith("find_user_id"):
            found.add(result["content"])
        elif name == "get_user_details":
            opened.add(args["user_id"])
    return found, opened


def saved_wrong_by_tool(tools: Any, change: Change) -> bool:
    """True if the source tool saved another item's price or options on a changed item."""
    if change.tool != "modify_pending_order_items":
        return False
    for item in tools.db.orders[change.target].items:
        if item.item_id in change.args["new_item_ids"]:
            variant = tools.db.products[item.product_id].variants[item.item_id]
            if (item.price, item.options) != (variant.price, variant.options):
                return True
    return False


def replay_chat(store: Store, chat: Chat) -> ChatRecord:
    """Replay every order change and check each result against the recorded one."""
    changes: list[Change] = []
    looked_again = False
    for name, args, result in tool_calls(chat):
        if name in ORDER_CHANGES:
            changes.append(Change(name, args, not result["error"], result["content"]))
        elif name in ("get_order_details", "get_user_details") and not result["error"]:
            target = args.get("order_id") or args.get("user_id")
            looked_again |= target in {c.target for c in changes if c.ok}

    found, opened = customers_seen(chat)
    if len(found | opened) > 1:
        raise ReplayError(f"chat {chat.id}: more than one customer")
    customer = next(iter(found | opened), None)
    record = ChatRecord(
        chat.id, chat.task, chat.split, customer, bool(found), None, None, changes, looked_again
    )
    if customer is None:
        if record.done:
            raise ReplayError(f"chat {chat.id}: a change was saved for an unknown customer")
        return record

    tools = store.session(customer, [c.target for c in changes])
    record.before = snapshot(tools, customer)
    for number, change in enumerate(changes):
        try:
            result = apply(tools, change).model_dump()
        except ValueError:
            result = None
        if (result is not None) != change.ok:
            raise ReplayError(f"chat {chat.id}, change {number}: success and failure differ")
        if change.ok:
            if result != json.loads(change.recorded):
                raise ReplayError(f"chat {chat.id}, change {number}: result differs")
            change.source_bug = saved_wrong_by_tool(tools, change)
    record.after = snapshot(tools, customer)
    return record
