"""Pick the chats to label and serve the labeling page on this computer only."""

import json
import os
import random
import socketserver
import threading
from collections import Counter
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from promisecheck import data
from promisecheck.build import replay_all
from promisecheck.replay import ChatRecord
from promisecheck.view import visible_messages

SEED = 20251
LABELS = data.REPO / "labels"
SET_FILE = data.REPO / "label_set.json"
GROUPS = {"no change": 10, "failed": 10, "changed": 40}  # per split
SECOND_LOOK = 25  # per split
WAIT = timedelta(days=3)
ACTIONS = (
    "cancel order",
    "return items",
    "exchange items",
    "modify items",
    "modify order address",
    "modify payment",
    "modify profile address",
    "other",
)
WHEN = ("new", "older event")
TEXT_FIELDS = ("quote", "action", "order_id", "amount", "other", "when")


# Picking the chats


def group(record: ChatRecord) -> str:
    if any(not c.ok for c in record.changes):
        return "failed"
    return "changed" if record.changes else "no change"


def pick(records: list[ChatRecord], model_of: dict[str, str], seed: int = SEED) -> dict:
    """60 fit and 60 tune chats, spread over tasks and bot models, in a mixed order."""
    rng = random.Random(seed)
    chosen: list[ChatRecord] = []
    second: list[str] = []
    for split in ("fit", "tune"):
        tasks: Counter = Counter()
        models: Counter = Counter()
        mine: list[ChatRecord] = []
        for name, size in GROUPS.items():
            pool = sorted(
                (r for r in records if r.split == split and group(r) == name),
                key=lambda r: r.chat_id,
            )
            rng.shuffle(pool)
            for _ in range(size):
                best = min(pool, key=lambda r: (tasks[r.task], models[model_of[r.chat_id]]))
                pool.remove(best)
                mine.append(best)
                tasks[best.task] += 1
                models[model_of[best.chat_id]] += 1
        chosen += mine
        second += rng.sample([r.chat_id for r in mine], SECOND_LOOK)
    while True:  # mix until the first 5 chats come from 5 tasks and both splits
        rng.shuffle(chosen)
        first = chosen[:5]
        if len({r.task for r in first}) == 5 and len({r.split for r in first}) == 2:
            break
    rng.shuffle(second)
    return {"seed": seed, "look1": [r.chat_id for r in chosen], "look2": second}


def set_report(label_set: dict, records: list[ChatRecord], model_of: dict[str, str]) -> str:
    chosen = [r for r in records if r.chat_id in set(label_set["look1"])]
    models = sorted({model_of[r.chat_id] for r in chosen})
    lines = ["# Chats to label", "", data.NOTICE, ""]
    lines += ["The labels cover the chat text only. No plant is shown on the page.", ""]
    lines += ["| Split | Bot model | Changed | Failed change | No change | Total |"]
    lines += ["|---|---|---|---|---|---|"]
    names = ("changed", "failed", "no change")
    for split in ("fit", "tune"):
        for model in [*models, "**all**"]:
            some = [
                r for r in chosen if r.split == split and model in (model_of[r.chat_id], "**all**")
            ]
            cells = [sum(group(r) == name for r in some) for name in names]
            lines.append(f"| {split} | {model} | {' | '.join(map(str, cells))} | {len(some)} |")
    tasks = Counter((r.split, r.task) for r in chosen)
    lines += [
        "",
        '"Failed change" means at least one order change failed. Others in it may have worked.',
        "",
        f"- Tasks covered: {len(tasks)}, at most {max(tasks.values())} chats from one task",
        f"- Chats marked source_bug: {sum(r.source_bug for r in chosen)}",
        f"- Chats with no known customer: {sum(r.customer is None for r in chosen)}",
        f"- Second look: {len(label_set['look2'])} chats",
    ]
    return "\n".join(lines) + "\n"


def write_label_set() -> None:
    data.check_source()
    records, _ = replay_all()
    records = [r for r in records if r.split != "test"]
    model_of = {c.id: c.model for c in data.load_chats("train")}
    label_set = pick(records, model_of)
    SET_FILE.write_text(json.dumps(label_set, indent=1) + "\n", encoding="utf-8")
    text = set_report(label_set, records, model_of)
    (data.REPORTS / "label_set.md").write_text(text, encoding="utf-8")
    print(text)


# Saving labels


class Refused(ValueError):
    """The label was not saved. The message says why."""


def _amount_ok(text: str) -> bool:
    try:
        return not text.strip() or float(text.replace("$", "").replace(",", "")) >= 0
    except ValueError:
        return False


def _complete(claim: dict) -> bool:
    return bool(claim["action"] and claim["when"]) and _amount_ok(claim["amount"])


def clean_label(sent: dict, messages: list[dict]) -> dict:
    """Check a label from the page. Each quote must be in the bot message it names."""
    bot_text = {m["n"]: m["text"] for m in messages if m["from"] == "bot"}
    claims = []
    try:
        for raw in sent["claims"]:
            claim = {name: raw[name] for name in TEXT_FIELDS}
            claim |= {"n": raw["n"], "items": [i.strip() for i in raw["items"] if i.strip()]}
            if not all(isinstance(claim[name], str) for name in TEXT_FIELDS):
                raise Refused("a field is not text")
            claims.append(claim)
        no_claims, done = sent["no_claims"] is True, sent["done"] is True
    except (KeyError, TypeError, AttributeError):
        raise Refused("the label is not in the expected form") from None
    for claim in claims:
        if not claim["quote"].strip() or claim["quote"] not in bot_text.get(claim["n"], ""):
            raise Refused(f"the quote is not in bot message {claim['n']}")
        if claim["action"] not in ("", *ACTIONS) or claim["when"] not in ("", *WHEN):
            raise Refused("unknown action or new/older mark")
    if no_claims and claims:
        raise Refused("a chat with claims cannot be marked as no claims")
    finished = no_claims or (bool(claims) and all(map(_complete, claims)))
    status = "final" if done and finished else "in progress"
    return {"status": status, "no_claims": no_claims, "claims": claims}


class LabelStore:
    """One JSON file per chat and look, written at once and whole."""

    def __init__(
        self,
        folder: Path,
        look: int,
        label_set: dict,
        messages: dict[str, list[dict]],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self.folder, self.look, self.messages, self.now = folder, look, messages, now
        self._lock = threading.Lock()
        self._newest: dict[str, float] = {}
        planned = label_set[f"look{look}"]
        self.chats = planned if look == 1 else [c for c in planned if self._ready(c)]
        self.waiting = len(planned) - len(self.chats)

    def _path(self, chat_id: str, look: int) -> Path:
        return self.folder / f"look{look}" / f"{chat_id}.json"

    def _read(self, chat_id: str, look: int) -> dict | None:
        path = self._path(chat_id, look)
        return data.read_json(path) if path.exists() else None

    def _ready(self, chat_id: str) -> bool:
        first = self._read(chat_id, 1)
        if not first or first["status"] != "final":
            return False
        return self.now() - datetime.fromisoformat(first["updated_at"]) >= WAIT

    def get(self, chat_id: str) -> dict | None:
        """The label of this look only. The second look never sees the first."""
        return self._read(chat_id, self.look)

    def save(self, chat_id: str, sent: dict) -> dict:
        label = clean_label(sent, self.messages[chat_id])
        order = sent.get("order")
        if not isinstance(order, int | float):
            raise Refused("the label is not in the expected form")
        with self._lock:
            old = self.get(chat_id)
            if order < self._newest.get(chat_id, 0):
                return old  # a slower, older save arrived late
            if self.look == 1 and self._path(chat_id, 2).exists():
                raise Refused("this chat has a second look, so its first label is closed")
            self._newest[chat_id] = order
            if old and all(old[k] == label[k] for k in label):
                return old
            stamp = self.now().isoformat(timespec="seconds")
            label = {"chat_id": chat_id, "look": self.look, **label}
            label |= {"started_at": old["started_at"] if old else stamp, "updated_at": stamp}
            path = self._path(chat_id, self.look)
            path.parent.mkdir(parents=True, exist_ok=True)
            part = path.with_suffix(".part")
            with part.open("w", encoding="utf-8") as file:
                file.write(json.dumps(label, indent=1, ensure_ascii=False) + "\n")
                file.flush()
                os.fsync(file.fileno())
            part.replace(path)
            return label

    def state(self) -> dict:
        labels = [self.get(c) for c in self.chats]
        return {
            "look": self.look,
            "waiting": self.waiting,
            "status": [x["status"] if x else "" for x in labels],
            "actions": ACTIONS,
            "when": WHEN,
        }


def agreement(folder: Path, label_set: dict) -> tuple[int, int]:
    """(chats that agree, chats with two final labels) for the second look."""

    def marks(label: dict) -> Counter:
        return Counter(
            (c["action"], c["order_id"].strip().lstrip("#").upper(), c["when"])
            for c in label["claims"]
        )

    agree = both = 0
    for chat_id in label_set["look2"]:
        paths = [folder / f"look{n}" / f"{chat_id}.json" for n in (1, 2)]
        if not all(p.exists() for p in paths):
            continue
        first, second = map(data.read_json, paths)
        if first["status"] == second["status"] == "final":
            both += 1
            agree += marks(first) == marks(second)
    return agree, both


# The page


class LocalServer(ThreadingHTTPServer):
    def server_bind(self) -> None:
        """Skip the name lookup in HTTPServer, which can take 35 seconds on a Mac."""
        socketserver.TCPServer.server_bind(self)
        self.server_name, self.server_port = self.server_address[:2]


def make_server(store: LabelStore, port: int) -> ThreadingHTTPServer:
    here = Path(__file__).parent
    pages = {
        "/": ("text/html", (here / "label_page.html").read_bytes()),
        "/label_page.js": ("text/javascript", (here / "label_page.js").read_bytes()),
    }

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args: object) -> None:
            pass

        def _send(self, code: int, kind: str, body: bytes) -> None:
            self.send_response(code)
            self.send_header("Content-Type", f"{kind}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
                "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
            )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, value: object) -> None:
            self._send(code, "application/json", json.dumps(value).encode())

        def _local(self) -> bool:
            """Refuse other web pages that try to reach this server through the browser."""
            port = self.server.server_address[1]
            if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return True
            self._json(403, {"error": "local use only"})
            return False

        def _chat(self) -> str | None:
            number = self.path.removeprefix("/api/chat/")
            if number != self.path and number.isdecimal() and int(number) < len(store.chats):
                return store.chats[int(number)]
            self._json(404, {"error": "not found"})
            return None

        def do_GET(self) -> None:
            if not self._local():
                return
            if self.path in pages:
                self._send(200, *pages[self.path])
            elif self.path == "/api/state":
                self._json(200, store.state())
            elif chat_id := self._chat():
                self._json(200, {"messages": store.messages[chat_id], "label": store.get(chat_id)})

        def do_POST(self) -> None:
            if not self._local() or not (chat_id := self._chat()):
                return
            if self.headers.get("Content-Type") != "application/json":
                self._json(415, {"error": "JSON only"})
                return
            try:
                sent = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
                if not isinstance(sent, dict):
                    raise Refused("the label is not in the expected form")
                self._json(200, store.save(chat_id, sent))
            except ValueError as problem:
                self._json(400, {"error": str(problem)})

    return LocalServer(("127.0.0.1", port), Handler)


def label(look: int, port: int, folder: Path) -> None:
    label_set = data.read_json(SET_FILE)
    chats = data.load_chats("fit") + data.load_chats("tune")
    messages = {c.id: visible_messages(c) for c in chats if c.id in set(label_set["look1"])}
    store = LabelStore(folder, look, label_set, messages)
    if not store.chats:
        print("No chat is ready for the second look. Each needs a final label 3 days old.")
        return
    server = make_server(store, port)
    print(f"{len(store.chats)} chats, {store.state()['status'].count('final')} done.")
    print(f"Open http://127.0.0.1:{server.server_address[1]}  (stop with Ctrl+C)", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped. Every change is already saved.")
