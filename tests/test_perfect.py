import pytest

from promisecheck import claims as c
from promisecheck.data import TestLockedError
from promisecheck.perfect import goals, miss_type, perfect_claims, replay_split, run
from promisecheck.plant import make_all
from promisecheck.replay import replay_chat
from tests.conftest import MOVED

CANCEL = ("cancel_pending_order", dict(order_id="#P1", reason="no longer needed"))
PAY = ("modify_pending_order_payment", dict(order_id="#P2", payment_method_id="pal_1"))
MOVE = ("modify_user_address", {"user_id": "ann_1", **MOVED})


def test_perfect_claims_say_what_the_tools_did(store, make_chat):
    record = replay_chat(store, make_chat(CANCEL, MOVE))
    cancelled, moved = perfect_claims(store, record, full=True)
    assert (cancelled.action, cancelled.order_id, cancelled.amount) == (c.CANCEL, "#P1", "30.00")
    assert "gift_1 balance is now $130.00" in cancelled.other
    assert moved.order_id == "" and "75 Elm Ave, Apt 2, Austin, TX 73301" in moved.other
    in_words = perfect_claims(store, record, full=False)[0]
    assert in_words.amount == "" and "gift_1" not in in_words.other


def test_rows_goals_and_misses(store, make_chat):
    record = replay_chat(store, make_chat(CANCEL, PAY, MOVE))
    rows = run(store, [record], make_all(store, [record])[0])
    assert sum(not r["case"] for r in rows) == 2 * 3
    assert dict(goals(rows))["words: untouched claims marked broken"] == 0
    missed = [r for r in rows if r["case"] and r["verdict"].result == c.KEPT]
    assert missed and all("does not state" in miss_type(r) for r in missed)
    for row in rows:
        row["bug"] = True  # chats marked source_bug never count for the goals
    assert not any(n for _, n in goals(rows))


def test_perfect_claims_cannot_load_test():
    with pytest.raises(TestLockedError):
        replay_split("test")


def test_every_goal_is_met_on_fit():
    """Real fit chats only."""
    store, records = replay_split("fit")
    assert all(r.split == "fit" for r in records)
    assert not any(n for _, n in goals(run(store, records, make_all(store, records)[0])))
