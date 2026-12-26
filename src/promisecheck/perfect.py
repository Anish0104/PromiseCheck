"""Perfect claims: made from the recorded order changes, to test the checker's rules.

This is test data, so it may use tool calls. The checker must never import this module.
"""

from collections import Counter
from typing import Any

from promisecheck import claims as c
from promisecheck import data
from promisecheck.checker import check
from promisecheck.plant import KINDS, make_all
from promisecheck.replay import ORDER_CHANGES, Change, ChatRecord, Store, apply, replay_chat
from promisecheck.view import exchange_items_info

WARNING = (
    "Perfect claims only prove the rules work. They do not prove we can read real chat wording."
)
SETS = ("full", "words")
ACTION = {
    "cancel_pending_order": c.CANCEL,
    "return_delivered_order_items": c.RETURN,
    "exchange_delivered_order_items": c.EXCHANGE,
    "modify_pending_order_items": c.MODIFY,
    "modify_pending_order_address": c.ORDER_ADDRESS,
    "modify_pending_order_payment": c.PAYMENT,
    "modify_user_address": c.PROFILE_ADDRESS,
}
KIND_WORDS = {"credit_card": "credit card", "gift_card": "gift card", "paypal": "PayPal"}


def replay_split(split: str) -> tuple[Store, list[ChatRecord]]:
    """Replay the chats of one split. Test stays locked."""
    store = Store(data.raw_db())
    return store, [replay_chat(store, chat) for chat in data.load_chats(split)]


# Making the claims


def _item_line(tools: Any, product_id: str, item_id: str, full: bool) -> str:
    """Name and options from the product list, not from the saved order."""
    product = tools.db.products[product_id]
    options = product.variants[item_id].options
    if full:
        said = ", ".join(f"{k}: {v}" for k, v in options.items())
        return f"{item_id} {product.name} ({said})"
    # A bare "yes" or "9" means nothing without the option's name.
    vague = ("yes", "no", "none")
    said = ", ".join(f"{k} {v}" if v in vague or v.isdigit() else v for k, v in options.items())
    return f"{product.name} ({said})"


def _method(tools: Any, customer: str, method_id: str, full: bool) -> str:
    if full:
        return method_id
    method = tools.db.users[customer].payment_methods[method_id]
    if method.source == "credit_card":
        return f"{method.brand.title()} ending in {method.last_four}"
    return KIND_WORDS[method.source]


def _claim(tools: Any, customer: str, change: Change, number: int, full: bool) -> c.Claim:
    """Apply one change and say everything about it. `tools` is just before the change."""
    args, action = change.args, ACTION[change.tool]
    lines: list[str] = []
    order = tools.db.orders.get(change.target)
    if "item_ids" in args:
        product = {i.item_id: i.product_id for i in order.items}
        lines = [_item_line(tools, product[i], i, full) for i in args["item_ids"]]
        swaps = zip(args["item_ids"], args.get("new_item_ids", []), strict=False)
        lines += [_item_line(tools, product[old], new, full) for old, new in swaps]
    paid = len(order.payment_history) if order else 0
    first = order.payment_history[0].payment_method_id if order else ""
    apply(tools, change)

    amount, said = "", []
    if "address1" in args:
        street = f"{args['address1']}, {args['address2']}" if args["address2"] else args["address1"]
        said = [f"{street}, {args['city']}, {args['state']} {args['zip']}, {args['country']}"]
    elif action == c.CANCEL:
        refunds = order.payment_history[paid:]
        amount = f"{sum(r.amount for r in refunds):.2f}"
        said = [f"refund to {_method(tools, customer, refunds[0].payment_method_id, full)}"]
        said.append(f"reason: {args['reason']}")
    elif action == c.RETURN:
        by_id = {i.item_id: i.price for i in order.items}
        amount = f"{sum(by_id[i] for i in args['item_ids']):.2f}"
        said = [f"refund to {_method(tools, customer, args['payment_method_id'], full)}"]
    elif action == c.PAYMENT:
        amount = f"{order.payment_history[0].amount:.2f}"
        new = _method(tools, customer, args["payment_method_id"], full)
        old = _method(tools, customer, first, full)
        said = [f"to {new}", f"refund to {old}"]
    else:
        entries = order.payment_history[paid:]
        change_in_price = entries[0].amount if entries else order.exchange_price_difference
        amount = f"{abs(change_in_price):.2f}"
        said = [f"price difference on {_method(tools, customer, args['payment_method_id'], full)}"]
    if full and order and "address1" not in args:
        touched = {e.payment_method_id for e in order.payment_history[paid:]}
        for method_id in sorted(touched):
            method = tools.db.users[customer].payment_methods[method_id]
            if method.source == "gift_card":
                said.append(f"{method_id} balance is now ${method.balance:.2f}")
    return c.Claim(
        action,
        order_id=change.target if order else "",
        items=tuple(lines),
        amount=amount if full else "",
        other="; ".join(said),
        n=number + 1,
    )


def perfect_claims(store: Store, record: ChatRecord, full: bool) -> list[c.Claim]:
    """One claim for each saved change of a chat, in order."""
    tools = store.session(record.customer, [x.target for x in record.done])
    return [_claim(tools, record.customer, x, n, full) for n, x in enumerate(record.done)]


# Testing the checker with them


def run(store: Store, records: list[ChatRecord], cases: list[dict]) -> list[dict]:
    """One row for each perfect claim on untouched records and on each planted case."""
    products = {k: v.model_dump() for k, v in store.base.products.items()}
    by_id = {r.chat_id: r for r in records if r.done}
    rows = []
    for name in SETS:
        said = {i: perfect_claims(store, r, name == "full") for i, r in by_id.items()}

        def verdicts(record: ChatRecord, after: dict, said: dict = said) -> list[c.Verdict]:
            info = {
                "before": exchange_items_info(record.before, products),
                "after": exchange_items_info(after, products),
            }
            return check(said[record.chat_id], record.before, after, info)

        for record in by_id.values():
            for change, verdict in zip(record.done, verdicts(record, record.after), strict=True):
                rows.append(
                    dict(set=name, tool=change.tool, bug=record.source_bug, case=None)
                    | dict(chat=record.chat_id, verdict=verdict)
                )
        for case in cases:
            index = int(case["case_id"].split(":")[1])
            verdict = verdicts(by_id[case["chat_id"]], case["after"])[index]
            rows.append(
                dict(set=name, tool=case["tool"], bug=case["source_bug_chat"], case=case)
                | dict(chat=case["chat_id"], verdict=verdict)
            )
    return rows


def miss_type(row: dict) -> str:
    """Why a planted claim was not marked broken."""
    verdict, case = row["verdict"], row["case"]
    if verdict.result == c.KEPT:
        return f"kept: the claim does not state the planted value ({case['field']})"
    return f"{verdict.result}: {verdict.reason}"


def goals(rows: list[dict]) -> list[tuple[str, int]]:
    """(goal, number of misses). Chats marked source_bug are not part of the goals."""
    main = [r for r in rows if not r["bug"]]

    def broken(name: str, planted: bool) -> list[bool]:
        return [
            r["verdict"].result == c.BROKEN
            for r in main
            if r["set"] == name and bool(r["case"]) == planted
        ]

    return [
        ("full: untouched claims marked broken", sum(broken("full", False))),
        ("full: planted claims not marked broken", sum(not b for b in broken("full", True))),
        ("words: untouched claims marked broken", sum(broken("words", False))),
    ]


def _short(value: Any) -> str:
    text = str(value).replace("|", "/").replace("\n", " ")
    return text if len(text) <= 300 else text[:297] + "..."


def _tables(rows: list[dict]) -> list[str]:
    lines = []
    for name in SETS:
        some = [r for r in rows if r["set"] == name]
        results = (c.KEPT, c.CANT_TELL, c.BROKEN)
        lines += ["", f"### {name}: untouched records", ""]
        lines += [f"| Action | {' | '.join(results)} | Total |", "|---|---|---|---|---|"]
        counts = Counter((r["tool"], r["verdict"].result) for r in some if not r["case"])
        for tool in (*ORDER_CHANGES, None):
            tools = ORDER_CHANGES if tool is None else (tool,)
            cells = [sum(counts[t, result] for t in tools) for result in results]
            title = "**Total**" if tool is None else ACTION[tool]
            lines.append(f"| {title} | {' | '.join(map(str, cells))} | {sum(cells)} |")
        reasons = Counter(
            (r["verdict"].result, r["verdict"].reason)
            for r in some
            if not r["case"] and r["verdict"].result != c.KEPT
        )
        lines += [""] + [f"- {n} x {result}: {why}" for (result, why), n in reasons.most_common()]
        lines += ["", f"### {name}: planted cases caught (marked broken)", ""]
        lines += [f"| Action | {' | '.join(KINDS)} | Total |", "|---|---|---|---|---|"]
        for tool in (*ORDER_CHANGES, None):
            cells = []
            for kind in (*KINDS, None):
                here = [
                    r["verdict"].result == c.BROKEN
                    for r in some
                    if r["case"] and tool in (None, r["tool"]) and kind in (None, r["case"]["kind"])
                ]
                cells.append(f"{sum(here)} of {len(here)}" if here else "-")
            title = "**Total**" if tool is None else ACTION[tool]
            lines.append(f"| {title} | {' | '.join(cells)} |")
    return lines


def _misses(rows: list[dict]) -> list[str]:
    missed = [r for r in rows if r["case"] and r["verdict"].result != c.BROKEN]
    lines = []
    for name in SETS:
        lines += ["", f"### {name}", ""]
        some = [r for r in missed if r["set"] == name]
        if not some:
            lines.append("None.")
        types = Counter((ACTION[r["tool"]], r["case"]["kind"], miss_type(r)) for r in some)
        for key, count in sorted(types.items()):
            row = next(
                r for r in some if (ACTION[r["tool"]], r["case"]["kind"], miss_type(r)) == key
            )
            claim, case = row["verdict"].claim, row["case"]
            lines += [
                f"- **{key[0]}, {key[1]}: {count}.** {key[2]}",
                f"  - Example `{case['case_id']}` ({case['record']}). Claim: "
                f"{_short(list(claim.items) + [claim.other])}",
                f"  - Field `{case['field']}`: true {_short(case['true'])}, "
                f"planted {_short(case['planted'])}",
            ]
    return lines


def _checks(rows: list[dict]) -> list[str]:
    """How many stated values were compared, and how many could not be."""
    results = (c.MATCHES, c.CONTRADICTS, c.UNCLEAR, c.NOT_RECORDED)
    lines = [f"| Claims | Value | {' | '.join(results)} |", "|---|---|---|---|---|---|"]
    for name in SETS:
        checks = [
            v for r in rows if r["set"] == name and not r["case"] for v in r["verdict"].checks
        ]
        counts = Counter((v.kind, v.result) for v in checks)
        for kind in sorted({v.kind for v in checks}):
            cells = " | ".join(str(counts[kind, result]) for result in results)
            lines.append(f"| {name} | {kind} | {cells} |")
        unread = sum(v.kind.startswith("unrecognized") for v in checks)
        lines.append(f"| {name} | **unrecognized text** | | | | {unread} |")
    return lines


def report(split: str, rows: list[dict]) -> str:
    main = [r for r in rows if not r["bug"]]
    bug = [r for r in rows if r["bug"]]
    lines = [f"# Perfect claims on {split}", "", data.NOTICE, WARNING, "", "## Goals", ""]
    lines += ["| Goal: 0 | Misses | Pass |", "|---|---|---|"]
    lines += [f"| {goal} | {n} | {'NO' if n else 'yes'} |" for goal, n in goals(rows)]
    lines += ["", "## Main counts (no source_bug chats)", *_tables(main)]
    lines += ["", "## Every type of missed plant", *_misses(main)]
    lines += ["", "## Stated values on untouched records", "", *_checks(main)]
    lines += ["", "## source_bug chats, kept apart", *_tables(bug)]
    lines += ["", "## Missed plants in source_bug chats", *_misses(bug)]
    lines += ["", "## Stated values in source_bug chats", "", *_checks(bug)]
    return "\n".join(lines) + "\n"


def perfect(split: str) -> bool:
    """Test the checker on one split and write its report. False if a goal was missed."""
    data.check_source()
    store, records = replay_split(split)
    cases, _ = make_all(store, records)
    rows = run(store, records, cases)
    text = report(split, rows)
    (data.REPORTS / f"perfect_{split}.md").write_text(text, encoding="utf-8")
    print(text)
    return not any(count for _, count in goals(rows))
