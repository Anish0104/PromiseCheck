import json

import pytest

from promisecheck import data
from promisecheck.replay import ReplayError, replay_chat
from promisecheck.split import make_splits, task_customers
from promisecheck.view import checker_input, visible_messages
from tests.conftest import MOVED

CANCEL = ("cancel_pending_order", {"order_id": "#P1", "reason": "no longer needed"})
SWAP_TWO = (
    "modify_pending_order_items",
    dict(
        order_id="#P1", item_ids=["m1", "h1"], new_item_ids=["m2", "h2"], payment_method_id="card_1"
    ),
)


@pytest.fixture
def small_source(tmp_path):
    retail = tmp_path / "data/tau2/domains/retail"
    results = tmp_path / "data/tau2/results/final"
    retail.mkdir(parents=True)
    results.mkdir(parents=True)
    (retail / "split_tasks.json").write_text(json.dumps({"train": ["1", "2"], "test": ["3"]}))
    sims = [
        dict(id=f"c{t}", task_id=t, trial=0, messages=[{"role": "user", "content": "PRIVATE"}])
        for t in "123"
    ]
    (results / "botx_retail_default.json").write_text(json.dumps({"simulations": sims}))
    return tmp_path


def test_test_chats_fail_to_load_without_unlock(small_source):
    with pytest.raises(data.TestLockedError):
        data.load_chats("test", tau2=small_source)
    assert [c.id for c in data.load_chats("train", tau2=small_source)] == ["c1", "c2"]
    assert [c.id for c in data.load_chats("test", unlock_test=True, tau2=small_source)] == ["c3"]


def test_lock_holds_if_a_test_task_is_put_in_the_fit_list(small_source):
    bad = small_source / "splits.json"
    bad.write_text(json.dumps({"fit": ["1", "3"], "tune": ["2"]}))
    with pytest.raises(data.TestLockedError):
        data.load_chats("fit", tau2=small_source, splits_file=bad)


def test_printing_a_chat_never_shows_its_text(small_source):
    assert "PRIVATE" not in repr(data.load_chats("test", unlock_test=True, tau2=small_source))


def test_replay_rebuilds_before_and_after(store, make_chat):
    record = replay_chat(store, make_chat(CANCEL))
    assert record.before["orders"]["#P1"]["status"] == "pending"
    assert record.after["orders"]["#P1"]["status"] == "cancelled"
    assert record.after["user"]["payment_methods"]["gift_1"]["balance"] == 130.0
    # Each chat starts fresh: the first replay left nothing behind.
    assert replay_chat(store, make_chat()).before == record.before


def test_replay_stops_when_a_recorded_result_differs(store, make_chat):
    chat = make_chat(CANCEL)
    result = next(m for m in chat.messages if m["role"] == "tool" and "cancelled" in m["content"])
    result["content"] = result["content"].replace("no longer needed", "ordered by mistake")
    with pytest.raises(ReplayError):
        replay_chat(store, chat)


def test_failed_changes_twice_and_second_looks_are_noticed(store, make_chat):
    record = replay_chat(store, make_chat(CANCEL, CANCEL, look_after="#P1"))
    assert [c.ok for c in record.changes] == [True, False]
    assert record.looked_again and not record.same_record_twice
    move = ("modify_pending_order_address", {"order_id": "#P2", **MOVED})
    assert replay_chat(store, make_chat(move, move)).same_record_twice


def test_source_bug_is_marked_on_the_change_and_the_chat(store, make_chat):
    record = replay_chat(store, make_chat(SWAP_TWO))
    assert record.source_bug and record.changes[0].source_bug
    one = {**SWAP_TWO[1], "item_ids": ["m1"], "new_item_ids": ["m2"]}
    assert not replay_chat(store, make_chat((SWAP_TWO[0], one))).source_bug


def test_split_rules():
    customers = {"1": "a", "2": "b", "3": "b", "4": "c"}
    splits = make_splits(customers, train=["1", "2"], test=["3", "4"])
    assert splits == {"fit": ["1"], "tune": ["2"], "test": ["3", "4"], "clean_test": ["4"]}


def test_a_task_with_no_customer_stops_the_split(store, make_chat):
    record = replay_chat(store, make_chat())
    assert task_customers([record]) == {"7": "ann_1"}
    record.customer = None
    with pytest.raises(ValueError):
        task_customers([record])


def test_checker_input_holds_no_tool_data(raw, store, make_chat):
    chat = make_chat(CANCEL)
    record = replay_chat(store, chat)
    seen = checker_input(chat, record.before, record.after, raw["products"])
    assert set(seen) == {"messages", "before", "after", "exchange_items_info"}
    assert seen["exchange_items_info"] == {"before": {}, "after": {}}
    tool_text = [m["content"] for m in chat.messages if m["role"] == "tool"]
    shown = json.dumps(seen["messages"])
    assert "SECRET-NOTE" not in shown  # text sent along with a tool call
    assert "STOP" not in shown and "call_" not in shown and "made-up" not in shown
    assert not any(t in m["text"] for t in tool_text for m in seen["messages"])
    assert [m["n"] for m in visible_messages(chat)] == [1, 2, 3]  # no gaps


def test_checker_input_describes_only_the_new_exchange_items(raw, store, make_chat):
    swap = dict(order_id="#D1", item_ids=["m1"], new_item_ids=["m2"], payment_method_id="card_1")
    chat = make_chat(("exchange_delivered_order_items", swap))
    record = replay_chat(store, chat)
    info = checker_input(chat, record.before, record.after, raw["products"])["exchange_items_info"]
    assert info == {
        "before": {},
        "after": {"m2": {"name": "mug", "options": {"color": "blue"}, "price": 12.0}},
    }


@pytest.mark.slow
def test_real_data_reproduces_every_number():
    from promisecheck.build import checks, replay_all

    data.check_source()
    records, splits = replay_all()
    assert [r for r in checks(records, splits) if r[1] != r[2]] == []
    assert splits == data.read_json(data.SPLITS_FILE)
