import pytest

from promisecheck.build import write_lines
from promisecheck.plant import KINDS, Skip, differences, make_all, make_case
from promisecheck.replay import replay_chat
from tests.conftest import HOME, MOVED

GIFT = "payment_methods.gift_1.balance"
CANCEL = ("cancel_pending_order", dict(order_id="#P1", reason="no longer needed"))
RETURN = (
    "return_delivered_order_items",
    dict(order_id="#D1", item_ids=["m1", "h1"], payment_method_id="card_1"),
)
EXCHANGE = (
    "exchange_delivered_order_items",
    dict(
        order_id="#D1", item_ids=["m1", "h1"], new_item_ids=["m2", "h2"], payment_method_id="card_1"
    ),
)
MODIFY = (
    "modify_pending_order_items",
    dict(order_id="#P1", item_ids=["m1"], new_item_ids=["m2"], payment_method_id="gift_1"),
)
MODIFY_TWO = (
    "modify_pending_order_items",
    dict(
        order_id="#P1", item_ids=["m1", "h1"], new_item_ids=["m2", "h2"], payment_method_id="card_1"
    ),
)
MOVE = ("modify_pending_order_address", {"order_id": "#P1", **MOVED})
PAY = ("modify_pending_order_payment", dict(order_id="#P1", payment_method_id="card_1"))
MOVE_HOME = ("modify_user_address", {"user_id": "ann_1", **MOVED})

SWAP_FIELDS = {"exchange_new_items", "exchange_price_difference"}
# For each tool and kind: the only fields that may differ from the true after record.
MAY_DIFFER = [
    (CANCEL, "dropped", {"status", "cancel_reason", "payment_history", GIFT}),
    (CANCEL, "partly saved", {"payment_history", GIFT}),
    (CANCEL, "wrong value", {"payment_history", GIFT}),
    (RETURN, "dropped", {"status", "return_items", "return_payment_method_id"}),
    (RETURN, "partly saved", {"return_items"}),
    (RETURN, "wrong value", {"return_payment_method_id"}),
    (EXCHANGE, "dropped", {"status", "exchange_items", "exchange_payment_method_id", *SWAP_FIELDS}),
    (EXCHANGE, "partly saved", {"exchange_items", *SWAP_FIELDS}),
    (EXCHANGE, "wrong value", SWAP_FIELDS),
    (MODIFY, "dropped", {"status", "items", "payment_history", GIFT}),
    (MODIFY, "wrong value", {"items", "payment_history", GIFT}),
    (MODIFY_TWO, "dropped", {"status", "items", "payment_history"}),
    (MODIFY_TWO, "partly saved", {"items", "payment_history"}),
    (MOVE, "dropped", {"address"}),
    (MOVE, "partly saved", {"address"}),
    (MOVE, "wrong value", {"address"}),
    (PAY, "dropped", {"payment_history", GIFT}),
    (PAY, "partly saved", {"payment_history", GIFT}),
    (PAY, "wrong value", {"payment_history"}),
    (MOVE_HOME, "dropped", {"address"}),
    (MOVE_HOME, "partly saved", {"address"}),
    (MOVE_HOME, "wrong value", {"address"}),
]


@pytest.mark.parametrize("change,kind,allowed", MAY_DIFFER, ids=lambda v: str(v)[:40])
@pytest.mark.parametrize("with_others", [False, True])
def test_only_the_planted_fields_differ(store, make_chat, change, kind, allowed, with_others):
    """Also with unrelated changes before and after, which must stay saved."""
    other_order = ("cancel_pending_order", dict(order_id="#P2", reason="ordered by mistake"))
    changes = [other_order, change] if with_others else [change]
    if with_others and change is not MOVE_HOME:
        changes.append(MOVE_HOME)
    record = replay_chat(store, make_chat(*changes))
    case = make_case(store, record, int(with_others), kind)

    found = differences(record.after, case["after"])
    main = (case["record"], case["field"])
    assert found[main] == (case["true"], case["planted"])
    assert {field for _, field in found} == allowed
    assert {record_id for record_id, _ in found} <= {case["record"], "ann_1"}
    assert case["needs_label"] is True


def test_dropped_matches_a_chat_without_the_change(store, make_chat):
    both = replay_chat(store, make_chat(MOVE, RETURN))
    assert make_case(store, both, 0, "dropped")["after"] == (
        replay_chat(store, make_chat(RETURN)).after
    )


def test_a_return_plant_never_touches_an_amount(store, make_chat):
    record = replay_chat(store, make_chat(RETURN))
    for kind in KINDS:
        after = make_case(store, record, 0, kind)["after"]
        assert (
            after["orders"]["#D1"]["payment_history"]
            == (record.after["orders"]["#D1"]["payment_history"])
        )


def test_wrong_return_item_is_used_when_there_is_one_payment_method(raw, make_chat):
    from promisecheck.replay import Store

    raw["users"]["ann_1"]["payment_methods"] = {
        "card_1": raw["users"]["ann_1"]["payment_methods"]["card_1"]
    }
    one = (RETURN[0], {**RETURN[1], "item_ids": ["m1"]})
    store = Store(raw)
    case = make_case(store, _replay_in(store, make_chat(one)), 0, "wrong value")
    assert (case["field"], case["true"], case["planted"]) == ("return_items", ["m1"], ["h1"])
    with pytest.raises(Skip, match="every item returned"):
        make_case(store, _replay_in(store, make_chat(RETURN)), 0, "wrong value")


def _replay_in(store, chat):
    return replay_chat(store, chat)


@pytest.mark.parametrize(
    "changes,index,kind,reason",
    [
        ([MOVE, MOVE], 0, "dropped", "overwrote"),
        ([MOVE, MOVE], 1, "dropped", "unchanged"),
        ([("modify_user_address", {"user_id": "ann_1", **HOME})], 0, "dropped", "unchanged"),
        ([MODIFY], 0, "partly saved", "only one item"),
        ([MODIFY_TWO], 0, "wrong value", "source_bug"),
        ([PAY, CANCEL], 0, "partly saved", "carried"),
    ],
)
def test_skips_are_logged_with_a_reason(store, make_chat, changes, index, kind, reason):
    record = replay_chat(store, make_chat(*changes))
    with pytest.raises(Skip, match=reason):
        make_case(store, record, index, kind)
    _, skips = make_all(store, [record])
    assert any(reason in s["reason"] and s["change"] == index for s in skips)


def test_a_second_look_skips_the_whole_chat(store, make_chat):
    record = replay_chat(store, make_chat(CANCEL, look_after="#P1"))
    cases, skips = make_all(store, [record])
    assert cases == [] and len(skips) == len(KINDS)


def test_partly_saved_source_bug_change_is_saved_correctly(store, make_chat):
    record = replay_chat(store, make_chat(MODIFY_TWO))
    case = make_case(store, record, 0, "partly saved")
    assert case["source_bug_change"] and case["source_bug_chat"]
    catalog = {"m1": 10.0, "m2": 12.0, "h1": 20.0, "h2": 26.0}
    items = case["after"]["orders"]["#P1"]["items"]
    assert all(i["price"] == catalog[i["item_id"]] for i in items)
    assert len({i["item_id"] for i in items} & {"m2", "h2"}) == 1


def test_same_seed_gives_the_same_bytes(store, make_chat, tmp_path):
    changes = (CANCEL, RETURN, MOVE_HOME)
    for name in ("one", "two"):
        cases, skips = make_all(store, [replay_chat(store, make_chat(*changes))])
        write_lines(tmp_path / name, cases + skips)
    assert (tmp_path / "one").read_bytes() == (tmp_path / "two").read_bytes()


@pytest.mark.slow
def test_real_plants_follow_the_rules():
    from promisecheck import data
    from promisecheck.build import replay_all
    from promisecheck.replay import Store

    records, _ = replay_all()
    by_id = {r.chat_id: r for r in records}
    cases, skips = make_all(Store(data.raw_db()), records)
    assert len(cases) + len(skips) == 2640 * len(KINDS)
    assert len({c["case_id"] for c in cases}) == len(cases)
    for case in cases:
        record = by_id[case["chat_id"]]
        assert not record.looked_again
        found = differences(record.after, case["after"])
        assert found.pop((case["record"], case["field"])) == (case["true"], case["planted"])
        assert len(found) == len(case["also_changed"])
        # Only the changed record and the customer's gift card balance may differ.
        for record_id, field in found:
            assert record_id == case["record"] or field.endswith(".balance")
        if case["tool"] == "return_delivered_order_items":
            assert case["field"] != "payment_history" and not any(
                "payment_history" in f for _, f in found
            )
        if case["source_bug_change"]:
            assert case["kind"] != "wrong value"
