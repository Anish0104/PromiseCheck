"""Score a checking system: planted failures caught, and false alarms.

There is no command for this yet. It must not run on real labels before the second look
agrees on at least 45 of 50 chats.
"""

import random
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass

from promisecheck import data
from promisecheck.claims import BROKEN, EXCHANGE, MODIFY, PROFILE_ADDRESS, Verdict

SEED = 20251
DRAWS = 2000
LIMIT = "Perfect claims only prove the rules work. They do not prove we can read real chat wording."


@dataclass(frozen=True)
class Rate:
    hits: int
    total: int
    low: float
    high: float

    @property
    def share(self) -> float:
        return self.hits / self.total if self.total else float("nan")

    def __str__(self) -> str:
        if not self.total:
            return "no cases"
        return (
            f"{self.hits} of {self.total} ({self.share:.1%}, "
            f"95% range {self.low:.1%} to {self.high:.1%})"
        )


def one_case_per_chat(cases: Sequence[dict], seed: int = SEED) -> list[dict]:
    """Pick one planted case for each chat, so chats with many plants do not count more."""
    by_chat: dict[str, list[dict]] = defaultdict(list)
    for case in cases:
        by_chat[case["chat_id"]].append(case)
    return [
        random.Random(f"{seed}|{chat}").choice(sorted(by_chat[chat], key=lambda c: c["case_id"]))
        for chat in sorted(by_chat)
    ]


def caught(verdicts: Sequence[Verdict], action: str, record: str) -> bool:
    """True if a claim about the planted change is marked broken.

    The claim must name the planted order, or have been matched to it. A claim with no order
    counts only if it is the one claim of this action. "Exchange" and "modify" items are two
    words for the same action.
    """
    actions = {EXCHANGE, MODIFY} if action in (EXCHANGE, MODIFY) else {action}
    same = [v for v in verdicts if v.claim.action in actions]
    if action == PROFILE_ADDRESS:
        about = same
    else:
        about = [v for v in same if record in (v.record, v.claim.order_id)]
        if not about and len(same) == 1 and not same[0].claim.order_id and not same[0].record:
            about = same
    return any(v.result == BROKEN for v in about)


def false_alarm(verdicts: Sequence[Verdict]) -> bool:
    """True if any claim of an untouched chat is marked broken."""
    return any(v.result == BROKEN for v in verdicts)


def rate(rows: Sequence[tuple[str, bool]], seed: int = SEED, draws: int = DRAWS) -> Rate:
    """Share of hits in (task, hit) rows, with a 95% range from resampling whole tasks.

    Runs of one task are near-copies, so resampling chats would make the range too narrow.
    """
    by_task: dict[str, list[bool]] = defaultdict(list)
    for task, hit in rows:
        by_task[task].append(hit)
    tasks = [(sum(by_task[t]), len(by_task[t])) for t in sorted(by_task)]
    if not tasks:
        return Rate(0, 0, float("nan"), float("nan"))
    rng = random.Random(seed)
    shares = []
    for _ in range(draws):
        drawn = rng.choices(tasks, k=len(tasks))
        shares.append(sum(h for h, _ in drawn) / sum(n for _, n in drawn))
    shares.sort()
    low, high = shares[int(0.025 * draws)], shares[int(0.975 * draws) - 1]
    return Rate(sum(h for h, _ in tasks), sum(n for _, n in tasks), low, high)


def report(name: str, planted: Rate, alarms: Rate, tasks: int) -> str:
    return "\n".join(
        [
            f"# Score: {name}",
            "",
            data.NOTICE,
            LIMIT,
            "",
            f"- Planted failures caught: {planted}",
            f"- False alarms on untouched chats: {alarms}",
            f"- One planted case per chat. Ranges resample {tasks} whole tasks.",
            "",
        ]
    )
