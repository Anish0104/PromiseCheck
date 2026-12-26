"""Rebuild the records and the split, and check the numbers in CLAUDE.md."""

import json
from pathlib import Path

from promisecheck import data
from promisecheck.replay import ChatRecord, Store, replay_chat
from promisecheck.split import make_splits, task_customers

CLEAN_TEST = ["39", "40", "64", "65", "74", "77", "79", "90", "100", "108"]


def write_lines(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        for row in rows:
            file.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def replay_all() -> tuple[list[ChatRecord], dict[str, list[str]]]:
    """Replay every chat. Test is unlocked here because this step is automatic."""
    store = Store(data.raw_db())
    chats = data.load_chats("train") + data.load_chats("test", unlock_test=True)
    records = [replay_chat(store, chat) for chat in chats]
    tasks = data.repo_split()
    splits = make_splits(task_customers(records), tasks["train"], tasks["test"])
    split_of = {t: name for name in ("fit", "tune", "test") for t in splits[name]}
    for record in records:
        record.split = split_of[record.task]
    return records, splits


def checks(records: list[ChatRecord], splits: dict[str, list[str]]) -> list[tuple]:
    """Rows of (check, expected, actual). Expected numbers come from CLAUDE.md."""
    train = [r for r in records if r.split != "test"]
    test = [r for r in records if r.split == "test"]
    done = sum(len(r.done) for r in records)

    def chats(name: str) -> int:
        return sum(r.split == name for r in records)

    return [
        ("Chats", 1824, len(records)),
        # replay_chat raises on the first difference, so every counted change matched.
        ("Successful order changes, all replayed to the recorded result", 2640, done),
        ("Failed order changes", 280, sum(len(r.changes) for r in records) - done),
        ("Training tasks", 74, len({r.task for r in train})),
        ("Test tasks", 40, len({r.task for r in test})),
        ("Training chats", 1184, len(train)),
        ("Test chats", 640, len(test)),
        ("Training chats with a successful change", 1051, sum(bool(r.done) for r in train)),
        ("Test chats with a successful change", 554, sum(bool(r.done) for r in test)),
        (
            "Chats that look up a record again after changing it",
            13,
            sum(r.looked_again for r in records),
        ),
        (
            "Chats that change the same record twice or more",
            187,
            sum(r.same_record_twice for r in records),
        ),
        ("Chats where no find-user call worked", 15, sum(not r.found_by_search for r in records)),
        (
            "Chats with no known customer at all (plan)",
            14,
            sum(r.customer is None for r in records),
        ),
        ("Fit tasks", 34, len(splits["fit"])),
        ("Fit chats", 544, chats("fit")),
        ("Tune tasks", 40, len(splits["tune"])),
        ("Tune chats", 640, chats("tune")),
        ("Clean test tasks", ", ".join(CLEAN_TEST), ", ".join(splits["clean_test"])),
        (
            "Changes marked source_bug (plan)",
            64,
            sum(c.source_bug for r in records for c in r.changes),
        ),
    ]


def report(rows: list[tuple], records: list[ChatRecord]) -> str:
    lines = ["# Data check", "", data.NOTICE, f"Source commit: `{data.PINNED_COMMIT}`", ""]
    lines += ["| Check | Expected | Actual | Pass |", "|---|---|---|---|"]
    lines += [f"| {n} | {e} | {a} | {'yes' if e == a else 'NO'} |" for n, e, a in rows]
    lines += ["", "Rows marked (plan) were measured while planning and are not in CLAUDE.md.", ""]
    lines += ["## Chats marked source_bug", ""]
    lines += [
        "The source tool saves the last item's price and options on every item when it modifies "
        "two or more. The table above checks the whole source, so it includes these chats. "
        "Plant counts keep them apart.",
        "",
    ]
    for split in ("fit", "tune", "test"):
        marked = [r for r in records if r.split == split and r.source_bug]
        count = sum(c.source_bug for r in marked for c in r.changes)
        lines.append(f"- {split}: {len(marked)} chats, {count} changes")
    lines += ["", "## Chats with no customer found by a find-user call", ""]
    lines += ["| Chat | Task | Split | Customer |", "|---|---|---|---|"]
    for r in records:
        if not r.found_by_search:
            known = "known: profile opened directly" if r.customer else "unknown"
            lines.append(f"| {r.chat_id} | {r.task} | {r.split} | {known} |")
    return "\n".join(lines) + "\n"


def build() -> bool:
    """Write the records, split list and report. Returns False if any number is off."""
    data.check_source()
    records, splits = replay_all()
    rows = checks(records, splits)
    text = report(rows, records)
    data.REPORTS.mkdir(exist_ok=True)
    (data.REPORTS / "data_check.md").write_text(text, encoding="utf-8")
    print(text)
    if any(expected != actual for _, expected, actual in rows):
        print("A check failed. The split and records were not written.")
        return False
    data.SPLITS_FILE.write_text(json.dumps(splits, indent=1) + "\n", encoding="utf-8")
    write_lines(
        data.DATA / "records.jsonl",
        [
            {
                "chat_id": r.chat_id,
                "task": r.task,
                "split": r.split,
                "customer": r.customer,
                "source_bug": r.source_bug,
                "before": r.before,
                "after": r.after,
            }
            for r in records
        ],
    )
    return True
