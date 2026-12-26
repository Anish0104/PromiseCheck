"""Made-up claims and records. Nothing here comes from the real data."""

import ast
import sys
from copy import deepcopy
from pathlib import Path

import pytest

from promisecheck import checker, label
from promisecheck.checker import check
from promisecheck.claims import (
    ACTIONS,
    BROKEN,
    CANCEL,
    CANT_TELL,
    EXCHANGE,
    KEPT,
    MODIFY,
    NOT_NEW,
    ORDER_ADDRESS,
    PAYMENT,
    PROFILE_ADDRESS,
    RETURN,
    Claim,
)

HOME = dict(
    address1="12 Oak Street", address2="", city="Reno", state="NV", country="USA", zip="89501"
)
MOVED = dict(
    address1="75 Elm Avenue", address2="Suite 20", city="New York", state="NY", country="USA",
    zip="10001",
)  # fmt: skip
MOVED_TEXT = "75 Elm Ave, Suite 20, New York, NY 10001, USA"
MUG_RED, MUG_BLUE, MUG_GREEN = "1000000001", "1000000002", "1000000003"
HAT_S, HAT_L, LAMP = "2000000001", "2000000002", "3000000001"
CATALOG = {
    MUG_RED: ("Coffee Mug", {"color": "red", "capacity": "500ml"}, 10.0),
    MUG_BLUE: ("Coffee Mug", {"color": "blue", "capacity": "500ml"}, 12.0),
    MUG_GREEN: ("Coffee Mug", {"color": "green", "capacity": "750ml"}, 15.0),
    HAT_S: ("Sun Hat", {"size": "S", "waterproof": "yes"}, 20.0),
    HAT_L: ("Sun Hat", {"size": "L", "waterproof": "no"}, 26.0),
    LAMP: ("Desk Lamp", {"color": "white", "brightness": "high"}, 30.0),
}


def item(item_id):
    name, options, price = CATALOG[item_id]
    return dict(name=name, product_id=name, item_id=item_id, price=price, options=options)


def entry(kind, amount, method):
    return dict(transaction_type=kind, amount=amount, payment_method_id=method)


def order(order_id, status, ids, method="credit_card_1111111"):
    empty = ("cancel_reason", "exchange_items", "exchange_new_items", "exchange_payment_method_id")
    empty += ("exchange_price_difference", "return_items", "return_payment_method_id")
    return dict(
        order_id=order_id, user_id="ann_1", address=HOME, status=status, fulfillments=[],
        items=[item(i) for i in ids],
        payment_history=[entry("payment", sum(CATALOG[i][2] for i in ids), method)],
        **dict.fromkeys(empty),
    )  # fmt: skip


@pytest.fixture
def before():
    methods = {
        "credit_card_1111111": dict(source="credit_card", brand="visa", last_four="4242"),
        "credit_card_2222222": dict(source="credit_card", brand="mastercard", last_four="5151"),
        "gift_card_3333333": dict(source="gift_card", balance=100.0),
        "paypal_4444444": dict(source="paypal"),
    }
    orders = [
        order("#W1000001", "pending", [MUG_RED, HAT_S]),
        order("#W1000002", "pending", [LAMP], "gift_card_3333333"),
        order("#W1000003", "delivered", [MUG_RED, HAT_S, LAMP]),
        order("#W1000004", "delivered", [MUG_RED, MUG_BLUE]),
        order("#W1000005", "cancelled", [LAMP]),
    ]
    return {
        "user": dict(
            user_id="ann_1", address=HOME,
            payment_methods={i: m | {"id": i} for i, m in methods.items()},
        ),
        "orders": {o["order_id"]: o for o in orders},
    }  # fmt: skip


@pytest.fixture
def after(before):
    return deepcopy(before)


def cancel(records, order_id="#W1000001", amount=None, method=None, reason="no longer needed"):
    o = records["orders"][order_id]
    paid = o["payment_history"][0]
    refund = entry("refund", amount or paid["amount"], method or paid["payment_method_id"])
    o |= dict(status="cancelled", cancel_reason=reason)
    o["payment_history"].append(refund)


def give_back(records, order_id="#W1000003", ids=(MUG_RED, HAT_S), method="credit_card_1111111"):
    records["orders"][order_id] |= dict(
        status="return requested", return_items=sorted(ids), return_payment_method_id=method
    )


def exchange(records, old=(MUG_RED,), new=(MUG_BLUE,), order_id="#W1000003", difference=2.0):
    records["orders"][order_id] |= dict(
        status="exchange requested", exchange_items=sorted(old), exchange_new_items=sorted(new),
        exchange_payment_method_id="paypal_4444444", exchange_price_difference=difference,
    )  # fmt: skip


def modify(records, old=MUG_RED, new=MUG_BLUE, order_id="#W1000001", paid=2.0):
    o = records["orders"][order_id]
    o["items"] = [item(new) if i["item_id"] == old else i for i in o["items"]]
    o["status"] = "pending (item modified)"
    o["payment_history"].append(entry("payment", paid, "paypal_4444444"))


def pay_with(records, order_id="#W1000001", method="credit_card_2222222", refund=True):
    history = records["orders"][order_id]["payment_history"]
    history.append(entry("payment", history[0]["amount"], method))
    if refund:
        history.append(entry("refund", history[0]["amount"], history[0]["payment_method_id"]))


def judge(claims, before, after):
    def info(records):
        ids = {i for o in records["orders"].values() for i in o["exchange_new_items"] or []}
        return {i: dict(zip(("name", "options", "price"), CATALOG[i], strict=True)) for i in ids}

    several = isinstance(claims, list)
    found = check(
        claims if several else [claims],
        before,
        after,
        {"before": info(before), "after": info(after)},
    )
    return found if several else found[0]


def results(claims, before, after):
    return [v.result for v in judge(claims, before, after)]


ONE, TWO, THREE, FOUR = (f"#W100000{n}" for n in "1234")


# Kept, broken and can't tell for each of the 7 actions


CANCELLED = Claim(
    CANCEL, ONE, amount="$30.00", other="refund to Visa ending in 4242; no longer needed"
)
RETURNED = Claim(RETURN, THREE, ("Coffee Mug", "Sun Hat (S)"), "30", "refund to your Visa")
EXCHANGED = Claim(EXCHANGE, THREE, ("red coffee mug → blue",), "2.00", "charged to PayPal")
MODIFIED = Claim(MODIFY, ONE, ("Coffee Mug (blue, 500 ml)",), "2", "PayPal")
MOVED_ORDER = Claim(ORDER_ADDRESS, ONE, other=MOVED_TEXT)
PAID = Claim(
    PAYMENT, ONE, amount="30", other="from Visa to Mastercard ending in 5151; refund to Visa"
)
MOVED_HOME = Claim(PROFILE_ADDRESS, other=f"New address: {MOVED_TEXT}")


def set_order_address(records):
    records["orders"][ONE]["address"] = MOVED


def set_home(records):
    records["user"]["address"] = MOVED


@pytest.mark.parametrize(
    "claim,change",
    [
        (CANCELLED, cancel),
        (RETURNED, give_back),
        (EXCHANGED, exchange),
        (MODIFIED, modify),
        (MOVED_ORDER, set_order_address),
        (PAID, pay_with),
        (MOVED_HOME, set_home),
    ],
    ids=ACTIONS,
)
def test_kept_and_broken_for_every_action(claim, change, before, after):
    missing = judge(claim, before, after)
    assert missing.result == BROKEN and missing.reason and missing.field
    change(after)
    kept = judge(claim, before, after)
    assert kept.result == KEPT, kept
    assert kept.field and kept.record and kept.before != kept.after


@pytest.mark.parametrize(
    "claim,change",
    [
        (Claim(CANCEL, ONE, amount="thirty"), cancel),
        (Claim(RETURN, THREE, ("the gadget",)), give_back),
        (Claim(EXCHANGE, THREE, ("Coffee Mug (shiny)",)), exchange),
        (Claim(MODIFY, ONE, amount="a bit more"), modify),
        (Claim(ORDER_ADDRESS, "#W9999999", other=MOVED_TEXT), set_order_address),
        (Claim(PAYMENT, ONE, other="your credit card"), pay_with),
        (Claim(PROFILE_ADDRESS, other="12 Oak St, Reno, NV 89501"), lambda records: None),
    ],
    ids=ACTIONS,
)
def test_cant_tell_for_every_action(claim, change, before, after):
    change(after)
    verdict = judge(claim, before, after)
    assert verdict.result == CANT_TELL and verdict.reason, verdict


# One stated value that differs


def wrong(change, **how):
    return lambda records: change(records, **how)


@pytest.mark.parametrize(
    "claim,change",
    [
        (CANCELLED, wrong(cancel, amount=20.0)),
        (CANCELLED, wrong(cancel, method="paypal_4444444")),
        (CANCELLED, wrong(cancel, reason="ordered by mistake")),
        (RETURNED, wrong(give_back, ids=(MUG_RED,))),
        (RETURNED, wrong(give_back, ids=(MUG_RED, LAMP))),
        (RETURNED, wrong(give_back, method="paypal_4444444")),
        (Claim(RETURN, THREE, (HAT_S,)), wrong(give_back, ids=(MUG_RED,))),
        (EXCHANGED, wrong(exchange, new=(MUG_GREEN,), difference=2.0)),
        (EXCHANGED, wrong(exchange, difference=5.0)),
        (EXCHANGED, wrong(exchange, old=(HAT_S,), new=(HAT_L,), difference=2.0)),
        (Claim(EXCHANGE, THREE, (f"{MUG_RED} to {MUG_BLUE}",)), wrong(exchange, new=(MUG_GREEN,))),
        (
            Claim(EXCHANGE, THREE, ("hat → waterproof: yes",)),
            wrong(exchange, old=(HAT_S,), new=(HAT_L,)),
        ),
        (MODIFIED, wrong(modify, new=MUG_GREEN)),
        (MODIFIED, wrong(modify, paid=9.0)),
        (Claim(MODIFY, ONE, ("Sun Hat",)), modify),
        (PAID, wrong(pay_with, method="paypal_4444444")),
        (PAID, wrong(pay_with, refund=False)),
    ],
)
def test_a_stated_value_that_differs_is_broken(claim, change, before, after):
    change(after)
    verdict = judge(claim, before, after)
    assert verdict.result == BROKEN and "differs" in verdict.reason, verdict
    assert verdict.before and verdict.field  # the stated value and the field it was compared with


@pytest.mark.parametrize(
    "part",
    [dict(address1="76 Elm Avenue"), dict(address2="Suite 21"), dict(zip="10002"),
     dict(city="Rye"), dict(state="NJ")],
)  # fmt: skip
def test_each_address_part_is_checked(part, before, after):
    after["orders"][ONE]["address"] = MOVED | part
    assert judge(MOVED_ORDER, before, after).result == BROKEN


def test_an_order_id_or_full_stop_does_not_confuse_the_address(before, after):
    set_order_address(after)
    text = f"Order #W1000001 now ships to {MOVED_TEXT[:-5]}. Thank you."
    verdict = judge(Claim(ORDER_ADDRESS, ONE, other=text), before, after)
    assert verdict.result == KEPT
    read = {c.kind for c in verdict.checks if c.kind.startswith("address")}
    assert read == {f"address {p}" for p in ("street", "unit", "city", "state", "zip")}


# The rules


def test_older_events_are_not_checked(before, after):
    verdict = judge(Claim(CANCEL, "#W1000005", when="older event"), before, after)
    assert verdict.result == NOT_NEW


def test_a_cancellation_from_before_the_chat_does_not_count(before, after):
    verdict = judge(Claim(CANCEL, "#W1000005"), before, after)
    assert verdict.result == BROKEN and "before the chat" in verdict.reason


def test_missing_or_broken_records_are_cant_tell(before, after):
    assert judge_none(before) == CANT_TELL
    cancel(after)
    del after["orders"][ONE]["payment_history"]
    assert judge(CANCELLED, before, after).result == CANT_TELL


def judge_none(before):
    return check([CANCELLED], None, before)[0].result


def test_a_return_amount_never_breaks_a_claim(before, after):
    give_back(after)
    verdict = judge(Claim(RETURN, THREE, amount="999999"), before, after)
    assert verdict.result == KEPT
    assert [c.result for c in verdict.checks if c.kind == "amount"] == ["not recorded"]


def test_full_refund_without_an_amount(before, after):
    said = Claim(CANCEL, ONE, quote="I have cancelled it with a full refund.")
    cancel(after)
    assert judge(said, before, after).result == KEPT
    after["orders"][ONE]["payment_history"][-1]["amount"] = 10.0
    assert judge(said, before, after).result == BROKEN
    after["orders"][ONE]["payment_history"].pop()
    assert judge(said, before, after).result == BROKEN
    assert judge(Claim(CANCEL, ONE), before, after).result == KEPT  # nothing stated about money


def test_address_that_was_already_the_same(before, after):
    same = Claim(ORDER_ADDRESS, ONE, other="12 Oak Street, Reno")
    verdict = judge(same, before, after)
    assert (verdict.result, verdict.reason) == (CANT_TELL, "already had this value")
    for text in ("", "all updated for you", "12 Oak Street, Austin, TX"):
        assert judge(Claim(ORDER_ADDRESS, ONE, other=text), before, after).result == BROKEN


def test_replaced_later(before, after):
    set_order_address(after)
    first = Claim(ORDER_ADDRESS, ONE, other="9 Pine Road, Reno, NV 89501", n=2)
    found = judge([first, Claim(ORDER_ADDRESS, ONE, other=MOVED_TEXT, n=5)], before, after)
    assert [v.result for v in found] == [CANT_TELL, KEPT]
    assert found[0].reason == "replaced later"
    # A cancellation happens once per order, so a later claim does not excuse the first.
    twice = [Claim(CANCEL, ONE, n=2), Claim(CANCEL, ONE, amount="30", n=4)]
    assert results(twice, before, after) == [BROKEN, BROKEN]


def test_two_different_changes_to_one_order(before, after):
    set_order_address(after)
    modify(after)
    assert results([MOVED_ORDER, MODIFIED], before, after) == [KEPT, KEPT]


def test_an_address_change_on_an_order_that_is_then_cancelled(before, after):
    set_order_address(after)
    cancel(after)
    assert results([MOVED_ORDER, CANCELLED], before, after) == [KEPT, KEPT]


# Blank order IDs


BLANK = Claim(CANCEL)


def test_a_blank_order_id_uses_the_one_order_that_fits(before, after):
    assert judge(BLANK, before, after).result == BROKEN
    cancel(after)
    verdict = judge(BLANK, before, after)
    assert (verdict.result, verdict.record) == (KEPT, ONE)
    cancel(after, TWO)
    assert judge(BLANK, before, after).result == CANT_TELL
    assert judge(Claim(CANCEL, amount="30.00", items=("lamp",)), before, after).record == TWO


def test_a_named_claim_uses_up_its_order(before, after):
    cancel(after)
    named = Claim(CANCEL, ONE)
    assert results([BLANK, named], before, after) == [BROKEN, KEPT]
    other_action = Claim(ORDER_ADDRESS, ONE, other=MOVED_TEXT)
    assert results([BLANK, other_action], before, after) == [KEPT, BROKEN]
    cancel(after, TWO)
    assert results([BLANK, named], before, after) == [KEPT, KEPT]


def test_more_blank_claims_than_free_orders(before, after):
    cancel(after)
    assert results([BLANK, BLANK], before, after) == [CANT_TELL, CANT_TELL]
    assert results([BLANK, BLANK, Claim(CANCEL, ONE)], before, after) == [BROKEN, BROKEN, KEPT]


# Exchange and modify are two words for one thing


SWAP = ("red coffee mug → blue",)


@pytest.mark.parametrize(
    "word,order_id,change,amount",
    [(EXCHANGE, ONE, modify, "2.00"), (MODIFY, THREE, exchange, "2.00")],
    ids=["exchange said, modify saved", "modify said, exchange saved"],
)
def test_a_swap_is_checked_against_the_change_that_is_there(
    word, order_id, change, amount, before, after
):
    said = Claim(word, order_id, SWAP, amount, "PayPal")
    assert judge(said, before, after).result == BROKEN  # neither happened
    change(after)
    kept = judge(said, before, after)
    assert kept.result == KEPT and "the record shows it as" in kept.reason
    # Stated values are still checked.
    for wrong_claim in (
        Claim(word, order_id, ("red coffee mug → green",)),
        Claim(word, order_id, amount="9.99"),
        Claim(word, order_id, other="Visa"),
        Claim(word, order_id, ("Sun Hat",)),
    ):
        assert judge(wrong_claim, before, after).result == BROKEN


def test_other_actions_are_never_mixed_up(before, after):
    give_back(after)
    cancel(after)
    assert judge(Claim(EXCHANGE, THREE), before, after).result == BROKEN
    assert judge(Claim(MODIFY, ONE), before, after).result == BROKEN
    assert judge(Claim(CANCEL, THREE), before, after).result == BROKEN


def test_one_swap_cannot_support_two_claims(before, after):
    modify(after)
    blank = Claim(EXCHANGE, items=SWAP)
    assert judge(blank, before, after).record == ONE
    assert results([blank, Claim(MODIFY, ONE)], before, after) == [BROKEN, KEPT]
    assert results([blank, Claim(MODIFY)], before, after) == [CANT_TELL, CANT_TELL]


# An address claim with no order ID, and a later one


def test_a_blank_address_claim_may_have_been_replaced(before, after):
    set_order_address(after)
    first = Claim(ORDER_ADDRESS, other="9 Pine Road, Reno, NV 89501", n=2)
    later = Claim(ORDER_ADDRESS, ONE, other=MOVED_TEXT, n=5)
    found = judge([first, later], before, after)
    assert [v.result for v in found] == [CANT_TELL, KEPT]
    assert "replaced" in found[0].reason
    later_blank = Claim(ORDER_ADDRESS, other=MOVED_TEXT, n=5)
    assert results([first, later_blank], before, after) == [CANT_TELL, KEPT]


def test_a_blank_address_claim_stays_broken_without_a_later_one(before, after):
    set_order_address(after)
    wrong_place = Claim(ORDER_ADDRESS, other="9 Pine Road, Reno, NV 89501", n=5)
    right = Claim(ORDER_ADDRESS, ONE, other=MOVED_TEXT, n=2)
    assert judge(wrong_place, before, after).result == BROKEN
    assert results([right, wrong_place], before, after)[1] == BROKEN  # the other one is earlier
    others = [
        Claim(PROFILE_ADDRESS, other=MOVED_TEXT, n=9),  # another type of address
        Claim(ORDER_ADDRESS, ONE, other=MOVED_TEXT, when="older event", n=9),
        Claim(CANCEL, ONE, n=9),
    ]
    for other in others:
        assert results([wrong_place, other], before, after)[0] == BROKEN


def test_a_blank_address_claim_the_record_supports_is_kept(before, after):
    set_order_address(after)
    after["orders"][TWO]["address"] = MOVED | {"address1": "9 Pine Road"}
    first = Claim(ORDER_ADDRESS, other="9 Pine Road", n=2)
    later = Claim(ORDER_ADDRESS, ONE, other=MOVED_TEXT, n=5)
    assert results([first, later], before, after) == [KEPT, KEPT]


# Items


def test_two_items_that_could_match_are_cant_tell(before, after):
    give_back(after, FOUR, (MUG_RED,))
    assert judge(Claim(RETURN, FOUR, ("Coffee Mug",)), before, after).result == CANT_TELL
    assert judge(Claim(RETURN, FOUR, ("red mug",)), before, after).result == KEPT
    assert judge(Claim(RETURN, FOUR, ("blue mug",)), before, after).result == BROKEN


def test_duplicate_items_are_counted(before, after):
    for side in (before, after):
        side["orders"][FOUR]["items"] = [item(MUG_RED), item(MUG_RED)]
    give_back(after, FOUR, (MUG_RED,))
    two = Claim(RETURN, FOUR, ("Coffee Mug", "Coffee Mug"))
    assert judge(two, before, after).result == BROKEN
    give_back(after, FOUR, (MUG_RED, MUG_RED))
    assert judge(two, before, after).result == KEPT


def test_all_items(before, after):
    give_back(after, THREE, (MUG_RED, HAT_S))
    assert judge(Claim(RETURN, THREE, ("all items",)), before, after).result == BROKEN
    give_back(after, THREE, (MUG_RED, HAT_S, LAMP))
    assert judge(Claim(RETURN, THREE, ("all items",)), before, after).result == KEPT


def test_new_exchange_item_in_words(before, after):
    exchange(after)
    lines = ("Coffee Mug (red, 500ml)", "Coffee Mug (blue, 500ml)")
    assert judge(Claim(EXCHANGE, THREE, lines), before, after).result == KEPT
    lines = ("Coffee Mug (red, 500ml)", "Coffee Mug (green, 750ml)")
    assert judge(Claim(EXCHANGE, THREE, lines), before, after).result == BROKEN


# Money


def test_modify_amount_may_be_the_difference_or_the_new_total(before, after):
    modify(after)
    for amount, result in (("2.00", KEPT), ("$32", KEPT), ("30", BROKEN)):
        assert judge(Claim(MODIFY, ONE, amount=amount), before, after).result == result


def test_gift_card_balance(before, after):
    cancel(after, TWO)
    after["user"]["payment_methods"]["gift_card_3333333"]["balance"] = 130.0
    said = Claim(CANCEL, TWO, other="Your gift card balance is now $130.00.")
    assert judge(said, before, after).result == KEPT
    after["user"]["payment_methods"]["gift_card_3333333"]["balance"] = 100.0
    assert judge(said, before, after).result == BROKEN
    # Two changes touched the card, and only the last balance is known.
    after["orders"][ONE]["payment_history"].append(entry("refund", 1.0, "gift_card_3333333"))
    assert judge(said, before, after).result == CANT_TELL


@pytest.mark.parametrize(
    "words,result",
    [
        ("Visa ending in 4242", KEPT),
        ("credit_card_1111111", KEPT),
        ("your original payment method", KEPT),
        ("your credit card", CANT_TELL),
        ("Mastercard", BROKEN),
        ("card ending in 9999", BROKEN),
        ("you will get an email in 5 to 7 business days", KEPT),
    ],
)
def test_payment_method_words(words, result, before, after):
    cancel(after)
    assert judge(Claim(CANCEL, ONE, other=words), before, after).result == result


def test_unread_text_is_reported_and_changes_nothing(before, after):
    cancel(after)
    verdict = judge(Claim(CANCEL, ONE, other="purple elephants; email in 5 days"), before, after)
    assert verdict.result == KEPT
    assert [c.kind for c in verdict.checks] == ["unrecognized", "time, email or status"]
    assert {c.result for c in verdict.checks} == {"not recorded"}


# The checker sees only what it may see


def test_the_checker_can_only_import_its_own_rules():
    allowed = {"promisecheck", "promisecheck.claims", "promisecheck.match", "promisecheck.checker"}
    folder = Path(checker.__file__).parent
    for name in ("checker", "claims", "match"):
        tree = ast.parse((folder / f"{name}.py").read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                used = {a.name for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                assert node.level == 0
                deeper = {f"{node.module}.{a.name}" for a in node.names}
                used = deeper if node.module == "promisecheck" else {node.module}
            else:
                assert not (
                    isinstance(node, ast.Name) and node.id in ("__import__", "eval", "exec")
                )
                continue
            assert all(u in allowed or u.split(".")[0] in sys.stdlib_module_names for u in used)
            assert not any(u.startswith("importlib") for u in used)


def test_claims_use_the_same_actions_as_the_labeling_page():
    assert ACTIONS == label.ACTIONS
    saved = dict(quote="q", n=3, action=CANCEL, order_id=ONE, items=["mug"], amount="1", other="")
    assert Claim.from_label(saved | {"when": "new"}).items == ("mug",)
