"""Build the only input a checking system may see."""

import re

from promisecheck.data import Chat

# Stop signals of the customer simulator. They are not part of the conversation.
CONTROL_WORDS = re.compile(r"###(STOP|TRANSFER|OUT-OF-SCOPE)###")


def visible_messages(chat: Chat) -> list[dict]:
    """Messages the customer wrote or saw, numbered 1, 2, 3 with no gaps.

    A bot message with a tool call goes to the tool, so its text is left out. The numbers
    have no gaps because a gap would show where a tool was called.
    """
    shown = []
    for message in chat.messages:
        if message["role"] not in ("user", "assistant") or message.get("tool_calls"):
            continue
        text = CONTROL_WORDS.sub("", message.get("content") or "").strip()
        if text:
            sender = "customer" if message["role"] == "user" else "bot"
            shown.append({"n": len(shown) + 1, "from": sender, "text": text})
    return shown


def checker_input(chat: Chat, before: dict | None, after: dict | None) -> dict:
    """Visible messages plus the records before and after. Nothing else."""
    return {"messages": visible_messages(chat), "before": before, "after": after}
