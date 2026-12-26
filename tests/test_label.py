import json
import threading
from collections import Counter
from datetime import UTC, datetime, timedelta
from http.client import HTTPConnection

import pytest

from promisecheck.label import LabelStore, Refused, agreement, make_server

MESSAGES = [
    {"n": 1, "from": "customer", "text": "Please cancel #P1 <b>now</b>"},
    {"n": 2, "from": "bot", "text": "I have cancelled #P1.\nYou get $30.00 back."},
]
SET = {"look1": ["c1", "c2", "c3"], "look2": ["c2", "c1"]}
START = datetime(2026, 1, 1, tzinfo=UTC)


def claim(**changes):
    base = dict(quote="I have cancelled #P1.", n=2, action="cancel order", order_id="#P1")
    return base | dict(items=[], amount="30.00", other="", when="new") | changes


def sent(*claims, no_claims=False, done=True, order=1):
    return dict(claims=list(claims), no_claims=no_claims, done=done, order=order)


@pytest.fixture
def open_store(tmp_path):
    def open_store(look=1, days=0):
        messages = {c: MESSAGES for c in SET["look1"]}
        return LabelStore(tmp_path, look, SET, messages, lambda: START + timedelta(days=days))

    return open_store


def test_a_label_survives_closing_and_can_be_edited(open_store):
    open_store().save("c1", sent(claim(), claim(quote="$30.00", action="return items")))
    label = open_store(days=1).get("c1")
    assert label["status"] == "final" and len(label["claims"]) == 2
    again = open_store(days=1).save("c1", sent(claim(amount="31")))
    assert [c["amount"] for c in again["claims"]] == ["31"]
    assert again["started_at"] < again["updated_at"]


@pytest.mark.parametrize(
    "bad",
    [
        claim(quote="I cancelled #P1."),
        claim(quote="Please cancel", n=1),
        claim(quote=" "),
        claim(n=9),
        claim(action="refund everything"),
        claim(action="other"),
        claim(amount=3),
    ],
)
def test_bad_claims_are_refused_and_nothing_is_written(open_store, tmp_path, bad):
    with pytest.raises(Refused):
        open_store().save("c1", sent(bad))
    assert not list(tmp_path.rglob("*.json"))


def test_only_finished_labels_are_final(open_store):
    store = open_store()
    assert store.save("c1", sent(claim(when="")))["status"] == "in progress"
    assert store.save("c1", sent(claim(amount="ten")))["status"] == "in progress"
    assert store.save("c1", sent())["status"] == "in progress"
    assert store.save("c1", sent(no_claims=True))["status"] == "final"
    with pytest.raises(Refused):
        store.save("c1", sent(claim(), no_claims=True))


def test_a_late_older_save_does_not_win(open_store):
    store = open_store()
    store.save("c1", sent(claim(amount="2"), order=20))
    store.save("c1", sent(claim(amount="1"), order=10))
    assert store.get("c1")["claims"][0]["amount"] == "2"


def test_second_look_waits_three_days_and_hides_the_first(open_store):
    open_store().save("c1", sent(claim()))
    open_store(days=1).save("c2", sent(no_claims=True))
    open_store().save("c3", sent(no_claims=True))
    assert open_store(look=2, days=2.9).chats == []
    assert open_store(look=2, days=3).chats == ["c1"]
    second = open_store(look=2, days=4)
    assert second.chats == ["c2", "c1"]
    assert second.get("c1") is None and set(second.state()["status"]) == {""}
    second.save("c1", sent(claim()))
    with pytest.raises(Refused, match="closed"):
        open_store(days=5).save("c1", sent(no_claims=True))


def test_agreement_compares_action_order_and_mark(open_store, tmp_path):
    open_store().save("c1", sent(claim()))
    open_store().save("c2", sent(claim()))
    second = open_store(look=2, days=3)
    second.save("c1", sent(claim(order_id="p1", quote="cancelled", amount="")))
    second.save("c2", sent(claim(when="older event")))
    assert agreement(tmp_path, SET) == (1, 2)


def test_the_server_saves_reloads_and_stays_local(open_store):
    server = make_server(open_store(), 0)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    host, port = server.server_address
    assert host == "127.0.0.1"

    def ask(method, path, body=None, **headers):
        connection = HTTPConnection(host, port, timeout=5)
        connection.request(method, path, body and json.dumps(body), headers)
        reply = connection.getresponse()
        return reply.status, reply.read().decode()

    kind = {"Content-Type": "application/json"}
    try:
        assert ask("POST", "/api/chat/0", sent(claim()), **kind)[0] == 200
        status, text = ask("GET", "/api/chat/0")
        reply = json.loads(text)
        assert status == 200 and set(reply) == {"messages", "label"}
        assert reply["messages"] == MESSAGES
        assert reply["label"]["claims"][0]["amount"] == "30.00"
        assert ask("POST", "/api/chat/0", sent(claim(n=1)), **kind)[0] == 400
        assert ask("POST", "/api/chat/0", sent(claim()))[0] == 415
        assert ask("GET", "/api/chat/99")[0] == 404
        assert ask("GET", "/", Host="evil.example")[0] == 403
        assert ask("GET", "/")[0] == 200
    finally:
        server.shutdown()
        server.server_close()


@pytest.mark.slow
def test_the_120_real_chats():
    from promisecheck import data
    from promisecheck.build import replay_all
    from promisecheck.label import SET_FILE, group, pick

    records, _ = replay_all()
    by_id = {r.chat_id: r for r in records}
    model_of = {c.id: c.model for c in data.load_chats("train")}
    label_set = data.read_json(SET_FILE)
    assert label_set == pick([r for r in records if r.split != "test"], model_of)
    chosen = [by_id[c] for c in label_set["look1"]]
    assert len(set(label_set["look1"])) == 120
    assert Counter(r.split for r in chosen) == {"fit": 60, "tune": 60}
    assert Counter(map(group, chosen)) == {"changed": 80, "failed": 20, "no change": 20}
    assert len({r.task for r in chosen[:5]}) == 5
    assert len(set(label_set["look2"])) == 50
    assert set(label_set["look2"]) <= set(label_set["look1"])
