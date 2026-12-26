"""Plant one failure at a time in the after records and count the results."""

import hashlib
import random
from collections import Counter
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any

from promisecheck import data
from promisecheck.build import replay_all, write_lines
from promisecheck.replay import ORDER_CHANGES, Change, ChatRecord, Store, apply, snapshot

SEED = 20251
KINDS = ("dropped", "partly saved", "wrong value")

# The field that shows the plant, for each tool and kind.
MAIN_FIELD = {
    "cancel_pending_order": ("status", "payment_history", "payment_history"),
    "return_delivered_order_items": ("status", "return_items", None),  # None: set by the plant
    "exchange_delivered_order_items": ("status", "exchange_items", "exchange_new_items"),
    "modify_pending_order_items": ("items", "items", "items"),
    "modify_pending_order_address": ("address", "address", "address"),
    "modify_pending_order_payment": ("payment_history", "payment_history", "payment_history"),
    "modify_user_address": ("address", "address", "address"),
}


class Skip(Exception):
    """This case cannot be planted. The message is the reason that gets logged."""


def _with(change: Change, **new_args: Any) -> Change:
    return Change(change.tool, {**change.args, **new_args}, True, "")


def _add_to_gift_card(tools: Any, customer: str, method_id: str, amount: float) -> None:
    method = tools.db.users[customer].payment_methods[method_id]
    if method.source == "gift_card":
        method.balance = round(method.balance + amount, 2)


def _other_methods(tools: Any, customer: str, used: set[str]) -> list[str]:
    return sorted(set(tools.db.users[customer].payment_methods) - used)


def _change_one_digit(text: str, end: int, rng: random.Random) -> str:
    """Change one digit among the first `end` characters. A first digit never becomes 0."""
    spot = rng.randrange(end)
    choices = [d for d in "0123456789" if d != text[spot] and (spot or d != "0")]
    return text[:spot] + rng.choice(choices) + text[spot + 1 :]


def _cancel(tools: Any, customer: str, change: Change, kind: str, rng: random.Random) -> None:
    order = tools.db.orders[change.target]
    paid = len(order.payment_history)
    apply(tools, change)
    refunds = order.payment_history[paid:]
    if kind == "partly saved":
        for refund in refunds:
            _add_to_gift_card(tools, customer, refund.payment_method_id, -refund.amount)
        del order.payment_history[paid:]
        return
    refund = refunds[0]
    old_method, old_amount = refund.payment_method_id, refund.amount
    if len(order.items) > 1:
        refund.amount = round(old_amount - rng.choice(order.items).price, 2)
        if refund.amount <= 0:
            raise Skip("not possible: no believable refund amount")
    else:
        others = _other_methods(tools, customer, {old_method})
        if not others:
            raise Skip("not possible: one-item order and only one payment method")
        refund.payment_method_id = rng.choice(others)
    _add_to_gift_card(tools, customer, old_method, -old_amount)
    _add_to_gift_card(tools, customer, refund.payment_method_id, refund.amount)


def _return(tools: Any, customer: str, change: Change, kind: str, rng: random.Random) -> str | None:
    item_ids = list(change.args["item_ids"])
    if kind == "partly saved":
        if len(item_ids) < 2:
            raise Skip("not possible: only one item")
        item_ids.pop(rng.randrange(len(item_ids)))
        apply(tools, _with(change, item_ids=item_ids))
        return None
    # A return record has no amount, so only the method or an item can be wrong.
    order = apply(tools, change)
    others = _other_methods(tools, customer, {change.args["payment_method_id"]})
    if others:
        order.return_payment_method_id = rng.choice(others)
        return "return_payment_method_id"
    not_returned = sorted({i.item_id for i in order.items} - set(item_ids))
    if not not_returned:
        raise Skip("not possible: one payment method and every item returned")
    item_ids[rng.randrange(len(item_ids))] = rng.choice(not_returned)
    order.return_items = sorted(item_ids)
    return "return_items"


def _swap_items(tools: Any, customer: str, change: Change, kind: str, rng: random.Random) -> None:
    """Exchange or modify items."""
    old, new = list(change.args["item_ids"]), list(change.args["new_item_ids"])
    modify = change.tool == "modify_pending_order_items"
    if kind == "partly saved":
        if len(old) < 2:
            raise Skip("not possible: only one item")
        if modify and len(old) > 2:
            raise Skip("source_bug: more than one item pair would remain")
        spot = rng.randrange(len(old))
        del old[spot], new[spot]
        apply(tools, _with(change, item_ids=old, new_item_ids=new))
        return
    if modify and len(old) > 1:
        raise Skip("source_bug: wrong value not allowed")
    spot = rng.randrange(len(old))
    items = tools.db.orders[change.target].items
    product = next(i.product_id for i in items if i.item_id == old[spot])
    variants = tools.db.products[product].variants
    choices = sorted(v for v in variants if variants[v].available and v not in {*old, *new})
    rng.shuffle(choices)
    for choice in choices:
        new[spot] = choice
        try:
            apply(tools, _with(change, new_item_ids=new))
            return
        except ValueError:  # for example, the gift card cannot cover this version
            continue
    raise Skip("not possible: no other version can be saved")


def _address(tools: Any, customer: str, change: Change, kind: str, rng: random.Random) -> None:
    db = tools.db
    on_order = change.tool == "modify_pending_order_address"
    old = (db.orders if on_order else db.users)[change.target].address.model_dump()
    args = change.args
    street, place = ("address1", "address2"), ("city", "state", "country", "zip")
    if kind == "partly saved":
        if all(args[k] == old[k] for k in street) or all(args[k] == old[k] for k in place):
            raise Skip("not possible: street and place did not both change")
        apply(tools, _with(change, **{k: old[k] for k in place}))
        return
    number = len(args["address1"]) - len(args["address1"].lstrip("0123456789"))
    fields = [("zip", len(args["zip"]))] + ([("address1", number)] if number else [])
    name, end = rng.choice(fields)
    if not args[name][:end].isdigit():
        raise Skip("not possible: no digit to change")
    apply(tools, _with(change, **{name: _change_one_digit(args[name], end, rng)}))


def _payment(tools: Any, customer: str, change: Change, kind: str, rng: random.Random) -> None:
    order = tools.db.orders[change.target]
    if kind == "partly saved":
        apply(tools, change)
        refund = order.payment_history.pop()
        _add_to_gift_card(tools, customer, refund.payment_method_id, -refund.amount)
        return
    used = {order.payment_history[0].payment_method_id, change.args["payment_method_id"]}
    others = _other_methods(tools, customer, used)
    if not others:
        raise Skip("not possible: no third payment method")
    try:
        apply(tools, _with(change, payment_method_id=rng.choice(others)))
    except ValueError:
        raise Skip("not possible: the third payment method cannot cover the order") from None


PLANTERS: dict[str, Callable[..., str | None]] = {
    "cancel_pending_order": _cancel,
    "return_delivered_order_items": _return,
    "exchange_delivered_order_items": _swap_items,
    "modify_pending_order_items": _swap_items,
    "modify_pending_order_address": _address,
    "modify_pending_order_payment": _payment,
    "modify_user_address": _address,
}


def differences(true: dict, planted: dict) -> dict[tuple, tuple]:
    """Every field that differs, as {(record ID, field): (true value, planted value)}."""

    def flat(records: dict) -> dict[tuple, Any]:
        user = records["user"]
        fields = {(user["user_id"], k): v for k, v in user.items() if k != "payment_methods"}
        for method_id, method in user["payment_methods"].items():
            fields |= {
                (user["user_id"], f"payment_methods.{method_id}.{k}"): method[k] for k in method
            }
        for order_id, order in records["orders"].items():
            fields |= {(order_id, k): v for k, v in order.items()}
        return fields

    a, b = flat(true), flat(planted)
    return {key: (a.get(key), b.get(key)) for key in sorted(a | b) if a.get(key) != b.get(key)}


def _same_effect(field: str, first: tuple, last: tuple) -> bool:
    """True if a field differs at the end in the same way as right after the plant."""
    if first == last:
        return True
    if field.endswith(".balance"):  # later changes may move both balances by the same amount
        return round(first[1] - first[0], 2) == round(last[1] - last[0], 2)
    if field == "payment_history":  # later changes may add the same entries to both
        tails = [end[len(start) :] for start, end in zip(first, last, strict=True)]
        starts_kept = all(e[: len(s)] == s for s, e in zip(first, last, strict=True))
        return starts_kept and tails[0] == tails[1]
    return False


def _run(
    store: Store, record: ChatRecord, index: int, plant: Callable[[Any, Change], None]
) -> tuple[dict, dict]:
    """Replay the saved changes, using `plant` for one of them.

    Returns the records right after that change and at the end. Calls that failed in the
    chat stay failed: the bot already told the customer about them.
    """
    tools = store.session(record.customer, [c.target for c in record.done])
    middle = {}
    for number, change in enumerate(record.done):
        if number == index:
            plant(tools, change)
            middle = snapshot(tools, record.customer)
            continue
        try:
            apply(tools, change)
        except ValueError:
            raise Skip("a later change fails after the plant") from None
    return middle, snapshot(tools, record.customer)


def make_case(store: Store, record: ChatRecord, index: int, kind: str, seed: int = SEED) -> dict:
    """Plant one failure in one saved change. Raises Skip if it cannot be done cleanly."""
    if record.looked_again:
        raise Skip("the bot looks at the record again after a change")
    change = record.done[index]
    rng = random.Random(f"{seed}|{record.chat_id}|{index}|{kind}")
    field = MAIN_FIELD[change.tool][KINDS.index(kind)]

    def plant(tools: Any, target: Change) -> None:
        nonlocal field
        if kind != "dropped":
            field = PLANTERS[target.tool](tools, record.customer, target, kind, rng) or field

    true_middle, true_end = _run(store, record, index, lambda tools, c: apply(tools, c))
    if true_end != record.after:
        raise RuntimeError(f"chat {record.chat_id}: the true replay changed")
    middle, end = _run(store, record, index, plant)

    first, last = differences(true_middle, middle), differences(true_end, end)
    key = (change.target, field)
    if key not in first:
        raise Skip("the plant leaves the records unchanged")
    if key not in last:
        raise Skip("a later change overwrote the planted error")
    if any(k not in first or not _same_effect(k[1], first[k], last[k]) for k in last):
        raise Skip("a later change carried the planted error further")
    return {
        "case_id": f"{record.chat_id}:{index}:{kind.replace(' ', '_')}",
        "chat_id": record.chat_id,
        "split": record.split,
        "kind": kind,
        "tool": change.tool,
        "record": change.target,
        "field": field,
        "true": last[key][0],
        "planted": last[key][1],
        "also_changed": [
            {"record": k[0], "field": k[1], "true": v[0], "planted": v[1]}
            for k, v in last.items()
            if k != key
        ],
        "source_bug_change": change.source_bug,
        "source_bug_chat": record.source_bug,
        "needs_label": True,
        "after": deepcopy(end),
    }


def make_all(
    store: Store, records: list[ChatRecord], seed: int = SEED
) -> tuple[list[dict], list[dict]]:
    """Try every saved change with every kind. Returns the cases and the skips."""
    cases, skips = [], []
    for record in records:
        for index, change in enumerate(record.done):
            for kind in KINDS:
                try:
                    cases.append(make_case(store, record, index, kind, seed))
                except Skip as reason:
                    skips.append(
                        {
                            "chat_id": record.chat_id,
                            "split": record.split,
                            "change": index,
                            "kind": kind,
                            "tool": change.tool,
                            "record": change.target,
                            "source_bug_chat": record.source_bug,
                            "reason": str(reason),
                        }
                    )
    return cases, skips


def _table(first: str, rows: list[str], entries: list[dict], key: str) -> list[str]:
    """Counts with one line per row value, and one column per split and kind."""
    columns = [(s, k) for s in ("fit", "tune", "test") for k in KINDS]
    counts = Counter((e[key], e["split"], e["kind"]) for e in entries)
    lines = [f"| {first} | " + " | ".join(f"{s} {k}" for s, k in columns) + " | Total |"]
    lines.append("|---" * (len(columns) + 2) + "|")
    for row in rows:
        cells = [counts[(row, *c)] for c in columns]
        lines.append(f"| {row} | " + " | ".join(map(str, cells)) + f" | {sum(cells)} |")
    totals = [sum(counts[(row, *c)] for row in rows) for c in columns]
    return [*lines, "| **Total** | " + " | ".join(map(str, totals)) + f" | {sum(totals)} |"]


def report(cases: list[dict], skips: list[dict]) -> str:
    lines = ["# Planted failures", "", data.NOTICE, ""]
    lines += [
        "A plant is not yet a broken promise. Every case is marked `needs_label` until a person "
        "labels its chat. One chat can give several cases, each with one plant.",
        "",
        f"Tried {len(cases) + len(skips)} (every saved change, three kinds): "
        f"{len(cases)} planted, {len(skips)} skipped.",
    ]
    parts = ((False, "Main counts (no source_bug chats)"), (True, "source_bug chats, kept apart"))
    for bug, title in parts:
        planted = [c for c in cases if c["source_bug_chat"] == bug]
        skipped = [s for s in skips if s["source_bug_chat"] == bug]
        lines += ["", f"## {title}", "", "### Planted", ""]
        lines += _table("Tool", list(ORDER_CHANGES), planted, "tool")
        lines += ["", "### Skipped", ""]
        lines += _table("Reason", sorted({s["reason"] for s in skipped}), skipped, "reason")
    return "\n".join(lines) + "\n"


def plant() -> None:
    """Write the cases, the skip log and the counts report, and print file hashes."""
    data.check_source()
    records, _ = replay_all()
    cases, skips = make_all(Store(data.raw_db()), records)
    outputs: list[Path] = [data.DATA / "plants.jsonl", data.DATA / "plant_skips.jsonl"]
    write_lines(outputs[0], cases)
    write_lines(outputs[1], skips)
    text = report(cases, skips)
    outputs.append(data.REPORTS / "plants.md")
    outputs[2].write_text(text, encoding="utf-8")
    print(text)
    for path in outputs:
        print(hashlib.sha256(path.read_bytes()).hexdigest(), path.relative_to(data.REPO))
