"""Made-up results only. No score here says anything about real chats."""

from promisecheck.claims import (
    BROKEN,
    CANCEL,
    CANT_TELL,
    EXCHANGE,
    KEPT,
    MODIFY,
    PROFILE_ADDRESS,
    Claim,
    Verdict,
)
from promisecheck.score import caught, false_alarm, one_case_per_chat, rate, report


def verdict(result, action=CANCEL, order_id="#W1", record="#W1"):
    return Verdict(Claim(action, order_id), result, "", record)


def test_caught_needs_a_broken_claim_about_the_planted_change():
    assert caught([verdict(BROKEN)], CANCEL, "#W1")
    assert not caught([verdict(KEPT)], CANCEL, "#W1")
    assert not caught([verdict(CANT_TELL)], CANCEL, "#W1")
    assert not caught([], CANCEL, "#W1")
    # Broken, but about another order or another action.
    assert not caught([verdict(KEPT), verdict(BROKEN, order_id="#W2", record="#W2")], CANCEL, "#W1")
    assert not caught([verdict(BROKEN, PROFILE_ADDRESS, "", "ann_1")], CANCEL, "#W1")
    assert caught([verdict(BROKEN, PROFILE_ADDRESS, "", "ann_1")], PROFILE_ADDRESS, "ann_1")
    # A claim with no order counts only if it is the only one of its action.
    blank = verdict(BROKEN, order_id="", record="")
    assert caught([blank], CANCEL, "#W1")
    assert not caught([blank, verdict(KEPT, order_id="#W2", record="#W2")], CANCEL, "#W1")


def test_exchange_and_modify_are_one_action_when_scoring():
    assert caught([verdict(BROKEN, EXCHANGE)], MODIFY, "#W1")
    assert caught([verdict(BROKEN, MODIFY)], EXCHANGE, "#W1")
    assert not caught([verdict(BROKEN, EXCHANGE)], CANCEL, "#W1")


def test_false_alarm_is_any_broken_claim():
    assert false_alarm([verdict(KEPT), verdict(BROKEN)])
    assert not false_alarm([verdict(KEPT), verdict(CANT_TELL)]) and not false_alarm([])


def test_one_case_per_chat_is_fixed_by_the_seed():
    cases = [dict(chat_id=c, case_id=f"{c}:{n}") for c in ("a", "b", "c") for n in range(9)]
    picked = one_case_per_chat(cases)
    assert [p["chat_id"] for p in picked] == ["a", "b", "c"]
    assert picked == one_case_per_chat(cases[::-1])
    assert any(picked != one_case_per_chat(cases, seed) for seed in range(5))


def test_the_range_resamples_tasks_not_chats():
    # 5 tasks where all 16 runs agree: 80 chats, but only 5 independent results.
    rows = [(task, task in "abc") for task in "abcde" for _ in range(16)]
    by_task = rate(rows)
    by_chat = rate([(str(n), hit) for n, (_, hit) in enumerate(rows)])
    assert (by_task.hits, by_task.total, by_task.share) == (48, 80, 0.6)
    assert by_task.high - by_task.low > 2 * (by_chat.high - by_chat.low)
    assert by_task.low <= 0.6 <= by_task.high
    assert rate(rows) == by_task  # same seed, same range


def test_edges():
    assert str(rate([])) == "no cases"
    everyone = rate([("a", True), ("b", True)])
    assert (everyone.share, everyone.low, everyone.high) == (1, 1, 1)


def test_the_report_says_what_it_does_not_prove():
    text = report("made-up", rate([("a", True)]), rate([("a", False)]), 1)
    assert "simulated" in text and "planted" in text
    assert "do not prove we can read real chat wording" in text
    assert "1 of 1 (100.0%" in text and "0 of 1 (0.0%" in text
