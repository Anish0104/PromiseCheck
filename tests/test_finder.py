"""Made-up messages only."""

import pytest

from promisecheck.checker import check
from promisecheck.claims import (
    CANCEL,
    EXCHANGE,
    KEPT,
    MODIFY,
    OLDER,
    ORDER_ADDRESS,
    PAYMENT,
    PROFILE_ADDRESS,
    RETURN,
)
from promisecheck.finder import find_claims
from tests.test_checker import after, before, cancel  # noqa: F401


@pytest.fixture
def find(before):  # noqa: F811
    def find(*texts, sender="bot"):
        messages = [{"n": n, "from": sender, "text": t} for n, t in enumerate(texts, 1)]
        return find_claims({"messages": messages, "before": before, "after": before})

    return find


@pytest.mark.parametrize(
    "text,action",
    [
        ("Order #W1000001 has been cancelled.", CANCEL),
        ("Your return request for order #W1000003 has been submitted.", RETURN),
        ("I've successfully processed the exchange for order #W1000003.", EXCHANGE),
        ("The items in your order #W1000001 have been updated.", MODIFY),
        ("The shipping address for order #W1000001 has been changed.", ORDER_ADDRESS),
        ("Order #W1000001's address has been updated to your default address.", ORDER_ADDRESS),
        ("Your default address has been updated.", PROFILE_ADDRESS),
        ("The payment method for order #W1000001 has been changed to PayPal.", PAYMENT),
    ],
)
def test_finds_each_action(find, text, action):
    (claim,) = find(text)
    assert claim.action == action and claim.n == 1 and claim.quote == text
    assert claim.order_id == (f"#{text.split('#')[1][:8]}" if "#" in text else "")


@pytest.mark.parametrize(
    "text",
    [
        "I can cancel order #W1000001 for you.",
        "I will cancel order #W1000001.",
        "Would you like order #W1000001 cancelled?",
        "Once the return has been processed, you will get an email.",
        "Order #W1000001 cannot be cancelled.",
        "The boots have been used, but we can process a return.",
        "The order status is now “return requested.”",
    ],
)
def test_offers_and_plans_are_not_claims(find, text):
    assert find(text) == []


def test_customer_messages_are_not_claims(find):
    assert find("Order #W1000001 has been cancelled.", sender="customer") == []


def test_values_two_orders_and_repeats(find):
    first = (
        "Both orders have been cancelled:\n"
        "1. Order #W1000001: $30.00 refund to Visa ending in 4242\n"
        "2. Order #W1000002: $30.00 refund to your gift card"
    )
    found = find(first, "As I said, order #W1000001 has been cancelled.")
    assert [(c.order_id, c.amount, c.other) for c in found] == [
        ("#W1000001", "$30.00", "Visa ending in 4242"),
        ("#W1000002", "$30.00", "gift card"),
    ]


def test_order_from_earlier_and_older_events(find):
    found = find("Is this about order #W1000001?", "It has been cancelled.")
    assert found[0].order_id == "#W1000001"
    assert find("Order #W1000005 has already been cancelled.")[0].when == OLDER


def test_address_is_read_without_the_order_id(find):
    text = "The address for order #W1000001 has been changed to 5 Elm St, Reno, NV 89501. Bye."
    (claim,) = find(text)
    assert claim.other == "5 Elm St, Reno, NV 89501"


def test_found_claims_can_be_checked(find, before, after):  # noqa: F811
    cancel(after)
    claims = find("Order #W1000001 has been cancelled. $30.00 will be refunded to your Visa.")
    assert [v.result for v in check(claims, before, after)] == [KEPT]
