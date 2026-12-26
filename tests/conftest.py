"""Tiny made-up store and chats. Nothing here comes from the real data."""

import json

import pytest

from promisecheck.data import Chat
from promisecheck.replay import Store

HOME = dict(address1="12 Oak St", address2="", city="Reno", state="NV", country="USA", zip="89501")
MOVED = dict(
    address1="75 Elm Ave", address2="Apt 2", city="Austin", state="TX", country="USA", zip="73301"
)


def _variant(item_id, price, color):
    return dict(item_id=item_id, options={"color": color}, available=True, price=price)


def _item(product, item_id, price, color):
    return dict(
        name=product, product_id=product, item_id=item_id, price=price, options={"color": color}
    )


def _order(order_id, status, items, method="card_1"):
    total = round(sum(i["price"] for i in items), 2)
    pay = dict(transaction_type="payment", amount=total, payment_method_id=method)
    return dict(
        order_id=order_id, user_id="ann_1", address=HOME, items=items, status=status,
        fulfillments=[], payment_history=[pay],
    )  # fmt: skip


@pytest.fixture
def raw():
    mug, hat = _item("mug", "m1", 10.0, "red"), _item("hat", "h1", 20.0, "red")
    return {
        "products": {
            "mug": dict(name="mug", product_id="mug", variants={
                "m1": _variant("m1", 10.0, "red"), "m2": _variant("m2", 12.0, "blue"),
                "m3": _variant("m3", 15.0, "green")}),
            "hat": dict(name="hat", product_id="hat", variants={
                "h1": _variant("h1", 20.0, "red"), "h2": _variant("h2", 26.0, "blue"),
                "h3": _variant("h3", 21.0, "green")}),
        },
        "users": {
            "ann_1": dict(
                user_id="ann_1", name=dict(first_name="Ann", last_name="Lee"), address=HOME,
                email="ann@example.com", orders=["#P1", "#P2", "#D1"],
                payment_methods={
                    "card_1": dict(
                        source="credit_card", id="card_1", brand="visa", last_four="1111"),
                    "gift_1": dict(source="gift_card", id="gift_1", balance=100.0),
                    "pal_1": dict(source="paypal", id="pal_1")}),
        },
        "orders": {
            "#P1": _order("#P1", "pending", [mug, hat], "gift_1"),
            "#P2": _order("#P2", "pending", [mug]),
            "#D1": _order("#D1", "delivered", [mug, hat]),
        },
    }  # fmt: skip


@pytest.fixture
def store(raw):
    return Store(raw)


@pytest.fixture
def make_chat(store):
    """Build a chat from order changes. Results are recorded by the real tools."""

    def make(*changes, look_after=None, chat_id="c1", split="fit"):
        tools = store.session("ann_1")
        messages = [{"role": "user", "content": "Hi, it is Ann."}]

        def call(name, args, result, error=False, text=None):
            number = f"call_{len(messages)}"
            calls = [{"id": number, "name": name, "arguments": args}]
            messages.append({"role": "assistant", "content": text, "tool_calls": calls})
            messages.append({"role": "tool", "id": number, "content": result, "error": error})

        call("find_user_id_by_email", {"email": "ann@example.com"}, "ann_1", text="SECRET-NOTE")
        for name, args in changes:
            try:
                result, error = json.dumps(getattr(tools, name)(**args).model_dump()), False
            except ValueError as problem:
                result, error = f"Error: {problem}", True
            call(name, args, result, error)
            messages.append({"role": "assistant", "content": f"All done with {name}."})
        if look_after:
            call("get_order_details", {"order_id": look_after}, "{}")
        messages.append({"role": "user", "content": "Thanks! ###STOP###"})
        return Chat(chat_id, "7", 0, "made-up", split, messages)

    return make
