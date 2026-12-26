"""A simple claim finder that uses only word patterns. It is the first baseline.

It gets the same input as every checking system and returns claims for the checker.
"""

import re
from dataclasses import replace

from promisecheck import match
from promisecheck.claims import (
    CANCEL,
    EXCHANGE,
    MODIFY,
    NEW,
    OLDER,
    ORDER_ADDRESS,
    PAYMENT,
    PROFILE_ADDRESS,
    RETURN,
    Claim,
)

ORDER_ID = re.compile(r"#?\bW\d{7}\b")
DONE = re.compile(
    r"\b(?:has|have|had)\b(?:\W+\w+){0,4}?\W+(?:been\b|successfully\b|\w+ed\b)"
    r"|\bI(?:'|’)ve\b|\bsuccessfully\b|\b(?:is|are) now\b|\ball set\b",
    re.I,
)
# If one of these comes before the "done" words, the bot is asking, offering or refusing.
NOT_DONE = re.compile(
    r"\b(?:if|once|when|after|before|would|could|can|cannot|unable|will|shall|may|please|until|"
    r"let me|not|no|neither|confirm that|confirm you)\b|n['’]t\b",
    re.I,
)
SETUP = r"process|submit|request|initiat|set up|approv|confirm|complet|creat|mark"
ACTION_WORDS = (
    (CANCEL, re.compile(r"\bcancell?ed\b|\bcancellation\b", re.I)),
    (RETURN, re.compile(rf"\breturn(?:s|ed)?\b.*?(?:{SETUP})|(?:{SETUP}).*?\breturn", re.I)),
    (EXCHANGE, re.compile(rf"\bexchang.*?(?:{SETUP})|\bexchanged\b|(?:{SETUP}).*?\bexchang", re.I)),
)
CHANGED = re.compile(r"\b(?:updated|changed|modified|upgraded|swapped|switched|replaced)\b", re.I)
OWN_ADDRESS = re.compile(r"\b(?:default|profile|account|user)\b", re.I)
MONEY = re.compile(r"\\?\$\s?[\d,]*\d(?:\.\d\d)?")
METHOD = re.compile(
    r"(?:\w+ )?(?:card )?\(?ending (?:in|with) \**\d+|\b(?:credit_card|gift_card|paypal)_\d+"
    r"|\bgift card\b|\bpaypal\b|\boriginal payment method\b|\bcredit card\b",
    re.I,
)
REASON = re.compile(r"no longer needed|ordered by mistake", re.I)


def sentences(text: str) -> list[str]:
    """Lines, cut again at sentence ends."""
    return [
        part.strip()
        for line in text.splitlines()
        for part in re.split(r"(?<=[.!?])[\"”]?\s+(?=[A-Z])", line)
        if part.strip()
    ]


def actions_in(sentence: str) -> list[str]:
    """The order changes a sentence says are done."""
    done = DONE.search(sentence)
    if not done or sentence.endswith("?"):
        return []

    def said_as_done(wording: re.Pattern) -> bool:
        m = wording.search(sentence)
        return bool(m) and not NOT_DONE.search(sentence[: max(m.end(), done.end())])

    found = [action for action, wording in ACTION_WORDS if said_as_done(wording)]
    if re.search(r"\bstatus\b", sentence, re.I):  # "status is now 'return requested'" is a repeat
        return [action for action in found if action == CANCEL]
    if said_as_done(CHANGED):
        if re.search(r"\baddress", sentence, re.I):
            # In "order #W1 was updated to your default address" only the order changed.
            changed = re.sub(r"\bto (?:match )?(?:your|the)\b.*", "", sentence, flags=re.I)
            own = bool(OWN_ADDRESS.search(changed))
            found += [PROFILE_ADDRESS] if own else []
            found += [ORDER_ADDRESS] if re.search(r"\border", changed, re.I) or not own else []
        elif re.search(r"\bpayment method", sentence, re.I):
            found.append(PAYMENT)
        elif not found and re.search(r"\border|\bitem", sentence, re.I):
            found.append(MODIFY)
    return found


def _order_ids(text: str) -> list[str]:
    return list(dict.fromkeys("#" + i.lstrip("#") for i in ORDER_ID.findall(text)))


def _about(message: str, order_id: str) -> str:
    """The lines about one order: from its ID up to the next order's ID."""
    if not order_id or len(_order_ids(message)) < 2:
        return message
    lines, inside = [], False
    for line in message.splitlines():
        if ids := _order_ids(line):
            inside = order_id in ids
        if inside:
            lines.append(line)
    return "\n".join(lines)


def _amount(action: str, text: str) -> str:
    near = r"refund|total" if action in (CANCEL, RETURN) else r"difference|charge|refund|additional"
    if action in (ORDER_ADDRESS, PROFILE_ADDRESS, PAYMENT):
        return ""
    for sentence in sentences(text):
        if re.search(near, sentence, re.I) and (money := MONEY.search(sentence)):
            return money[0].lstrip("\\")
    return ""


def _items(action: str, text: str, names: set[str]) -> tuple[str, ...]:
    if action not in (RETURN, EXCHANGE, MODIFY):
        return ()
    found = []
    for name in sorted(names):
        pattern = re.compile(rf"\b{re.escape(name)}s?\b(?:\s*\(([^)]*)\))?", re.I)
        if m := pattern.search(text):
            details = ORDER_ID.sub("", MONEY.sub("", m[1] or ""))
            details = re.sub(r"^\W*(?:order)?\W*$", "", details).strip(" ,")
            found.append((m.start(), f"{name} ({details})" if details else name))
    return tuple(line for _, line in sorted(found))


def _other(action: str, text: str) -> str:
    if action in (ORDER_ADDRESS, PROFILE_ADDRESS):
        parts, _ = match.read_address(re.sub(r"(?m)^[\s•*-]+|\bto\b:?", "\n", text))
        order = ("street", "unit", "city", "state", "zip")
        said = {k: f"Unit {v}" if k == "unit" else v for k, v in parts.items()}
        place = " ".join(said[k] for k in ("state", "zip") if k in said)
        return ", ".join([said[k] for k in order[:3] if k in said] + ([place] if place else []))
    said = [m[0].strip(" (") for m in [METHOD.search(text)] if m]
    if action == CANCEL and (reason := REASON.search(text)):
        said.append(reason[0])
    return "; ".join(said)


def find_claims(given: dict) -> list[Claim]:
    """Read the bot's messages and list what it says it has done."""
    names = {
        item["name"]
        for side in (given["before"], given["after"])
        if side
        for order in side["orders"].values()
        for item in order["items"]
    }
    claims: list[Claim] = []
    latest = ""  # the last order named alone in a message
    for message in given["messages"]:
        text = message["text"]
        in_message = _order_ids(text)
        if message["from"] == "bot":
            for sentence in sentences(text):
                for action in actions_in(sentence):
                    if action == PROFILE_ADDRESS:
                        orders = [""]
                    else:
                        orders = _order_ids(sentence) or in_message or [latest]
                    for order_id in orders:
                        about = sentence if len(in_message) > 1 and not order_id else text
                        about = _about(about, order_id)
                        claim = Claim(
                            action,
                            order_id,
                            _items(action, about, names),
                            _amount(action, about),
                            _other(action, about),
                            NEW,
                            sentence,
                            message["n"],
                        )
                        said = [c for c in claims if (c.action, c.order_id) == (action, order_id)]
                        if not said and re.search(r"\balready\b", sentence, re.I):
                            claim = replace(claim, when=OLDER)
                        moved = action in (ORDER_ADDRESS, PROFILE_ADDRESS) and claim.other
                        if not said or (moved and claim.other != said[-1].other):
                            claims.append(claim)
        if len(in_message) == 1:
            latest = in_message[0]
    return claims
