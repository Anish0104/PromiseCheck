"""Find the pinned source data and load chats. Test chats are locked."""

import json
import os
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

PINNED_COMMIT = "9daa383b5fe51615248e320759c86a9e100ba5fa"
REPO = Path(__file__).resolve().parents[2]
TAU2 = Path(os.environ.get("TAU2_BENCH", REPO.parent / "tau2-bench"))
DATA = REPO / "data"
REPORTS = REPO / "reports"
SPLITS_FILE = REPO / "splits.json"
NOTICE = "The chats are simulated (tau2-bench, MIT license) and the failures were planted."


class TestLockedError(RuntimeError):
    """Raised when test chats are asked for without the unlock option."""

    __test__ = False  # not a pytest class


@dataclass
class Chat:
    id: str
    task: str
    trial: int
    model: str
    split: str
    # Hidden from repr so an error message never prints chat text.
    messages: list[dict] = field(repr=False)


def check_source(tau2: Path = TAU2) -> None:
    """Stop unless the source is at the pinned commit with no edited files."""

    def git(*args: str) -> str:
        done = subprocess.run(["git", "-C", str(tau2), *args], capture_output=True, text=True)
        if done.returncode:
            raise SystemExit(f"Cannot read the source repo at {tau2}: {done.stderr.strip()}")
        return done.stdout.strip()

    if (head := git("rev-parse", "HEAD")) != PINNED_COMMIT:
        raise SystemExit(f"tau2-bench is at {head}, expected {PINNED_COMMIT}")
    if git("status", "--porcelain"):
        raise SystemExit("tau2-bench has edited files. Restore them first.")


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def repo_split(tau2: Path = TAU2) -> dict[str, list[str]]:
    """The repo's own task split: 'train' and 'test'."""
    return read_json(tau2 / "data/tau2/domains/retail/split_tasks.json")


def raw_db(tau2: Path = TAU2) -> dict:
    return read_json(tau2 / "data/tau2/domains/retail/db.json")


def load_chats(
    split: str,
    *,
    unlock_test: bool = False,
    tau2: Path = TAU2,
    splits_file: Path = SPLITS_FILE,
) -> list[Chat]:
    """Load the chats of 'train', 'fit', 'tune' or 'test', in a fixed order."""
    test_tasks = set(repo_split(tau2)["test"])
    if split in ("train", "test"):
        tasks = set(repo_split(tau2)[split])
    elif split in ("fit", "tune"):
        tasks = set(read_json(splits_file)[split])
    else:
        raise ValueError(f"unknown split: {split}")
    if tasks & test_tasks and not unlock_test:
        raise TestLockedError("Test chats are locked. Pass unlock_test=True for automatic steps.")
    chats = []
    for path in sorted((tau2 / "data/tau2/results/final").glob("*retail*.json")):
        model = path.name.split("_retail_")[0]
        for sim in read_json(path)["simulations"]:
            if sim["task_id"] in tasks:
                chats.append(
                    Chat(sim["id"], sim["task_id"], sim["trial"], model, split, sim["messages"])
                )
    return chats
