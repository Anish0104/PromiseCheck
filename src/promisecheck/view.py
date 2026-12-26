"""Build the only input a checking system may see."""

import re

from promisecheck.data import Chat

# Stop signals of the customer simulator. They are not part of the conversation.
CONTROL_WORDS = re.compile(r"###(STOP|TRANSFER|OUT-OF-SCOPE)###")


def visible_messages(chat: Chat) -> list[dict]:
    """Messages the customer wrote or saw, numbered 1, 2, 3 with no gaps.

    A bot message with a tool call goes to the tool, so its text is left out. The numbers
    have no gaps because a gap would show where a tool was called.
    """
    shown = []
    for message in chat.messages:
        if message["role"] not in ("user", "assistant") or message.get("tool_calls"):
            continue
        text = CONTROL_WORDS.sub("", message.get("content") or "").strip()
        if text:
            sender = "customer" if message["role"] == "user" else "bot"
            shown.append({"n": len(shown) + 1, "from": sender, "text": text})
    return shown


def exchange_items_info(records: dict | None, products: dict) -> dict:
    """Name, options and price of each new item in the customer's exchanges, by item ID.

    An exchange saves only the new item's ID. Nothing else from the product list is given.
    """
    orders = records["orders"].values() if records else []
    wanted = {i for order in orders for i in order["exchange_new_items"] or []}
    return {
        item_id: {
            "name": product["name"],
            "options": product["variants"][item_id]["options"],
            "price": product["variants"][item_id]["price"],
        }
        for product in products.values()
        for item_id in sorted(wanted & set(product["variants"]))
    }


def checker_input(chat: Chat, before: dict | None, after: dict | None, products: dict) -> dict:
    """The one input every checking system gets. Only the new exchange items use `products`."""
    return {
        "messages": visible_messages(chat),
        "before": before,
        "after": after,
        "exchange_items_info": {
            "before": exchange_items_info(before, products),
            "after": exchange_items_info(after, products),
        },
    }
