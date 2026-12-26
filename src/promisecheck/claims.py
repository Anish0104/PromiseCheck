"""The shape of a claim and of a verdict. A claim has the same fields as a hand label."""

from dataclasses import dataclass
from typing import Any

CANCEL = "cancel order"
RETURN = "return items"
EXCHANGE = "exchange items"
MODIFY = "modify items"
ORDER_ADDRESS = "modify order address"
PAYMENT = "modify payment"
PROFILE_ADDRESS = "modify profile address"
ACTIONS = (CANCEL, RETURN, EXCHANGE, MODIFY, ORDER_ADDRESS, PAYMENT, PROFILE_ADDRESS)

NEW, OLDER = "new", "older event"

KEPT, BROKEN, CANT_TELL = "kept", "broken", "can't tell"
NOT_NEW = "not a new promise"

MATCHES, CONTRADICTS = "matches", "contradicts"
NOT_RECORDED, UNCLEAR = "not recorded", "unclear"


@dataclass(frozen=True)
class Claim:
    action: str
    order_id: str = ""
    items: tuple[str, ...] = ()
    amount: str = ""
    other: str = ""
    when: str = NEW
    quote: str = ""
    n: int = 0

    @classmethod
    def from_label(cls, saved: dict) -> "Claim":
        """Read one claim of a saved hand label."""
        names = ("action", "order_id", "amount", "other", "when", "quote", "n")
        return cls(items=tuple(saved["items"]), **{name: saved[name] for name in names})


@dataclass(frozen=True)
class ValueCheck:
    """One stated value compared with the record."""

    kind: str
    stated: str
    result: str
    field: str = ""
    saved: Any = None


@dataclass(frozen=True)
class Verdict:
    claim: Claim
    result: str
    reason: str
    record: str = ""  # the order or user ID that was used
    field: str = ""  # the field that decided the verdict
    before: Any = None
    after: Any = None
    checks: tuple[ValueCheck, ...] = ()
