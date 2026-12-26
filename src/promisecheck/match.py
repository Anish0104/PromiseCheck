"""Listed rules that compare claim wording with saved values. No guessing, no fuzzy spelling."""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

# Words


UNITS = {
    "inches": "inch", "inch": "inch", "feet": "ft", "foot": "ft", "ft": "ft",
    "liters": "l", "liter": "l", "litre": "l", "l": "l", "ml": "ml",
    "pieces": "piece", "piece": "piece", "hours": "hour", "hour": "hour",
    "lbs": "lb", "lb": "lb", "gb": "gb", "tb": "tb", "mah": "mah", "mm": "mm", "mp": "mp",
    "bar": "bar", "w": "w", "k": "k", "x": "x", "cups": "cup", "cup": "cup",
    "degrees": "degree", "degree": "degree", "p": "p",
}  # fmt: skip
UNIT = re.compile(rf"(\d+(?:\.\d+)?)[\s-]*({'|'.join(sorted(UNITS, key=len, reverse=True))})\b")
SAME_WORD = {
    "s": "small", "m": "medium", "l": "large", "grey": "gray", "resistant": "resistance",
    "wifi": "wi fi", "canceled": "cancelled",
}  # fmt: skip
FILLER = set(
    "a an the and or with of in for to from by on at your you my this that new old original item "
    "items id ids product variant version model option one it its is was are were be been has have "
    "now will as same type style set each qty quantity both which i we our set up".split()
)
COLORS = "black blue brown gold gray green navy orange pink purple red silver tan white yellow"
SIZES = "small medium large xl xxl xs"
MATERIALS = (
    "bamboo canvas ceramic cotton fabric fleece glass hardshell iron latex leather mesh metal "
    "nylon olefin plastic polyester pvc rubber softshell synthetic urethane wood"
)
FAMILIES = {
    "color": set(COLORS.split()),
    "size": set(SIZES.split()),
    "material": set(MATERIALS.split()),
}


def words(text: str) -> list[str]:
    """Lowercase words without punctuation. Units, plurals and a few spellings are unified."""
    text = text.lower().replace("\\", "").replace("’", "'").replace('"', " inch ")
    text = re.sub(r"\$\s*[\d,]+(?:\.\d+)?", " ", text)
    text = re.sub(r"'s\b|'", "", text)
    text = re.sub(r"\b([a-z])[- ](shirt|reader)", r"\1\2", text)
    text = UNIT.sub(lambda m: f" {m[1]}{UNITS[m[2]]} ", text)
    text = re.sub(r"(?<!\d)\.|\.(?!\d)", " ", text).replace("%", " percent ")
    found = []
    for word in re.findall(r"[a-z0-9.]+", text):
        if word.endswith("ies") and len(word) > 4:
            word = word[:-3] + "y"
        elif word.endswith("s") and not word.endswith("ss") and len(word) > 3:
            word = word[:-1]
        found += SAME_WORD.get(word, word).split()
    return found


def find(part: list[str], whole: list[str]) -> int:
    """Where `part` starts inside `whole`, or -1."""
    size = len(part)
    spots = (i for i in range(len(whole) - size + 1) if whole[i : i + size] == part)
    return next(spots, -1) if part else -1


# Amounts


def amount(text: str) -> Decimal | None:
    """The size of an amount, without sign, `$` or commas. None if it is not a number."""
    try:
        value = abs(Decimal(text.replace("$", "").replace(",", "").replace("\\", "").strip()))
        return value.quantize(Decimal("0.01")) if value.is_finite() else None
    except InvalidOperation:
        return None


def cents(value: float) -> Decimal:
    return abs(Decimal(str(value))).quantize(Decimal("0.01"))


# Items

FIT, MAYBE, DIFFERENT, OTHER_PRODUCT = "fit", "maybe", "different", "other product"
PLAIN_NAME_WORDS = {"set", "kit", "machine", "maker", "cleaner"}
NO_WORDS = (["none"], ["no"], ["not", "resistance"])


@dataclass(frozen=True)
class Item:
    item_id: str
    name: str
    options: dict = field(hash=False)


def item_ids(line: str) -> list[str]:
    return re.findall(r"(?<!\d)\d{10}(?!\d)", line)


def _short_name(name: str) -> list[str]:
    """The one word that still names the product, such as 'keyboard' or 'luggage'."""
    strong = [w for w in words(name) if w not in PLAIN_NAME_WORDS]
    return strong[-1:]


def names_in(line: str, names: set[str]) -> set[str]:
    """Product names used in a line. A full name beats a one-word name."""
    said = words(line)
    full = {n for n in names if find(words(n), said) >= 0 or "".join(words(n)) in said}
    return full or {n for n in names if find(_short_name(n), said) >= 0}


def compare_options(line: str, item: Item, known: dict[str, set[str]]) -> str:
    """Compare the options a line states with an item's saved options.

    FIT: every word is explained. DIFFERENT: a stated option has another value.
    MAYBE: some words are not explained, so it is not clear.
    `known` holds option values seen elsewhere in the customer's records.
    """
    left = [w for w in words(re.sub(r"(?<!\d)\d{10}(?!\d)", " ", line))]
    joined = "".join(words(item.name))
    left = [w for w in left if w not in words(item.name) and w != joined]

    def take(part: list[str]) -> bool:
        spot = find(part, left)
        if spot >= 0:
            del left[spot : spot + len(part)]
        return spot >= 0

    options = sorted(item.options.items(), key=lambda kv: -len(words(kv[1])))
    open_options = []
    for key, value in options:
        name, saved = words(key), words(value)
        if saved in NO_WORDS:
            ways = [name + no for no in NO_WORDS] + [["no"] + name, ["without"] + name]
            ways += [["not"] + name, ["not", *name[-1:]], *([saved] if saved == ["none"] else [])]
        elif saved == ["yes"]:
            denied = any(find(no + name, left) >= 0 for no in (["no"], ["not"], ["without"]))
            denied = denied or any(find(name + no, left) >= 0 for no in NO_WORDS)
            ways = [] if denied else [[*name, "yes"], name]
        else:
            ways = [name + saved, saved + name, saved]
            if len(saved) == 1 and saved[0].isdigit():  # "1000-piece" for pieces: 1000
                ways.append([saved[0] + name[-1]])
        if not any(take(way) for way in ways):
            open_options.append((name, saved))
    different = False
    for name, saved in open_options:
        if find(name, left) >= 0:  # the option is named, with another value
            different = True
        family = FAMILIES.get(name[-1], set()) | known.get(" ".join(name), set())
        others = [words(v) for v in family]
        different |= any(o != saved and find(o, left) >= 0 for o in others if o)
        unit = re.fullmatch(r"[\d.]+([a-z]+)", saved[0]) if len(saved) == 1 else None
        if unit:
            different |= any(re.fullmatch(rf"[\d.]+{unit[1]}", w) for w in left)
    if different:
        return DIFFERENT
    option_words = {w for key in item.options for w in words(key)}
    return MAYBE if any(w not in FILLER | option_words for w in left) else FIT


def compare_item(line: str, item: Item, names: set[str], known: dict[str, set[str]]) -> str:
    """Compare a line without an item ID. `names` are all product names the records hold."""
    if item.name not in names_in(line, names):
        return OTHER_PRODUCT
    return compare_options(line, item, known)


def split_swap(line: str, names: set[str]) -> tuple[str, str] | None:
    """Split 'old → new'. ' to ' only counts if both sides name a product or an item ID."""
    parts = re.split(r"\s*(?:→|->|=>|⇒)\s*", line)
    if len(parts) == 2 and all(parts):
        old, new = parts
        if not item_ids(new) and not names_in(new, names):
            new = f"{' '.join(sorted(names_in(old, names)))} {new}"
        return old, new
    parts = re.split(r"\s+to\s+", line)
    if len(parts) == 2 and all(item_ids(p) or names_in(p, names) for p in parts):
        return parts[0], parts[1]
    return None


# Addresses

STATES = dict(
    pair.split(":")
    for pair in (
        "alabama:AL,alaska:AK,arizona:AZ,arkansas:AR,california:CA,colorado:CO,connecticut:CT,"
        "delaware:DE,district of columbia:DC,florida:FL,georgia:GA,hawaii:HI,idaho:ID,"
        "illinois:IL,indiana:IN,iowa:IA,kansas:KS,kentucky:KY,louisiana:LA,maine:ME,maryland:MD,"
        "massachusetts:MA,michigan:MI,minnesota:MN,mississippi:MS,missouri:MO,montana:MT,"
        "nebraska:NE,nevada:NV,new hampshire:NH,new jersey:NJ,new mexico:NM,new york:NY,"
        "north carolina:NC,north dakota:ND,ohio:OH,oklahoma:OK,oregon:OR,pennsylvania:PA,"
        "rhode island:RI,south carolina:SC,south dakota:SD,tennessee:TN,texas:TX,utah:UT,"
        "vermont:VT,virginia:VA,washington:WA,west virginia:WV,wisconsin:WI,wyoming:WY"
    ).split(",")
)
STREET_WORDS = {
    "street": "st", "st": "st", "avenue": "ave", "ave": "ave", "road": "rd", "rd": "rd",
    "drive": "dr", "dr": "dr", "lane": "ln", "ln": "ln", "boulevard": "blvd", "blvd": "blvd",
    "court": "ct", "ct": "ct", "place": "pl", "pl": "pl", "highway": "hwy", "hwy": "hwy",
    "parkway": "pkwy", "pkwy": "pkwy", "terrace": "ter", "ter": "ter", "circle": "cir",
    "cir": "cir", "square": "sq", "sq": "sq", "way": "way", "broadway": "broadway",
    "north": "n", "south": "s", "east": "e", "west": "w",
}  # fmt: skip
COUNTRIES = {"usa", "us", "united states", "united states of america", "u.s.", "u.s.a."}
_ROADS = "|".join(w for w in STREET_WORDS if w not in ("north", "south", "east", "west"))
STREET = re.compile(rf"\b\d+[a-z]?\s+(?:[\w.']+\s+)*?(?:{_ROADS})\b\.?", re.I)
UNIT_NUMBER = re.compile(
    r"(?:\b(?:apt|apartment|suite|ste|unit)\b\.?\s*#?|#)\s*([a-z]?\d+[a-z]?)\b", re.I
)
ZIP = re.compile(r"\b(\d{5})(?:-\d{4})?\b")
NOT_ADDRESS = re.compile(r"\$|\b(?:days?|hours?|weeks?|ending|card|paypal|balance|refund)", re.I)


def street(text: str) -> str:
    plain = re.findall(r"[a-z0-9]+", text.lower())
    return " ".join(STREET_WORDS.get(w, w) for w in plain)


def _state(text: str) -> tuple[str, str]:
    """(what stands before the state, state code) if the text ends with a state."""
    if m := re.fullmatch(r"(.*?)\s*\b([A-Z]{2})", text):
        if m[2] in STATES.values():
            return m[1].strip(), m[2]
    for name in sorted(STATES, key=len, reverse=True):
        if re.search(rf"\b{name}$", text.lower()):
            return text[: -len(name)].strip(), STATES[name]
    return text, ""


def read_address(text: str) -> tuple[dict[str, str], str]:
    """(stated address parts, the text that is not an address)."""
    parts: dict[str, str] = {}
    rest: list[str] = []
    text = re.sub(r"#?\bW\d{7}\b", " ", text)  # an order ID is not an apartment number
    text = re.sub(r"(?<=\d{5})\.(?=\s|$)", "\n", text)  # a sentence may end after a zip code
    pieces = [p.strip() for p in re.split(r"[,;\n]|\.\s*$", text) if p.strip()]
    for spot, piece in enumerate(pieces):
        if NOT_ADDRESS.search(piece):
            rest.append(piece)
            continue
        found = False
        if m := STREET.search(piece):
            parts.setdefault("street", m[0].strip(" ."))
            piece, found = piece[m.end() :].strip(" ."), True
        if m := UNIT_NUMBER.search(piece):
            parts.setdefault("unit", m[1])
            piece, found = (piece[: m.start()] + piece[m.end() :]).strip(" ."), True
        zip_code = ZIP.search(piece)
        if zip_code:
            piece = (piece[: zip_code.start()] + piece[zip_code.end() :]).strip(" .")
            piece = re.sub(r"(?i)\b(?:zip|postal)(?:\s+code)?\b\s*:?", "", piece).strip()
        if piece.lower() in COUNTRIES:
            parts.setdefault("country", "USA")
            piece, found = "", True
        elif (m := re.search(r"\s+(USA|United States)$", piece)) and _state(piece[: m.start()])[1]:
            parts.setdefault("country", "USA")
            piece = piece[: m.start()]
        plain = piece.rsplit(":", 1)[-1].strip()
        city, state = _state(plain)
        coming = pieces[spot + 1] if spot + 1 < len(pieces) else ""
        state_next = bool(coming) and bool(_state(ZIP.sub("", coming).strip())[1])
        if state and not city and state_next and "city" not in parts:
            city, state = plain, ""  # "New York, NY": the first is the city
        elif not state and not (plain and state_next and len(plain.split()) <= 3):
            city = ""
        if state:
            parts.setdefault("state", state)
        if city:
            parts.setdefault("city", city)
        if zip_code and (state or not piece or "state" in parts):
            parts.setdefault("zip", zip_code[1])
            found = True
        if not (found or state or city):
            rest.append(pieces[spot])
    return parts, "\n".join(rest)


def address_part_fits(part: str, stated: str, saved: dict) -> bool:
    if part == "street":
        whole = street(saved["address1"])
        return whole == street(stated) or whole.startswith(street(stated) + " ")
    if part == "unit":
        both = street(f"{saved['address1']} {saved['address2']}").split()
        return stated.lower() in both[1:]
    if part == "state":
        return STATES.get(saved["state"].lower(), saved["state"].upper()) == stated
    if part == "country":
        return saved["country"].lower() in COUNTRIES
    return saved[part].lower() == stated.lower()


# Payment methods

METHOD_ID = re.compile(r"\b(?:credit_card|gift_card|paypal|card)_\w+", re.I)
ENDING = re.compile(r"\bending\s*(?:in|with|:)?\s*[*x.#]*\s*(\d{3,})|\*{2,}\s*(\d{4})\b", re.I)
BRANDS = {"visa": "visa", "mastercard": "mastercard", "master card": "mastercard"}
KINDS = {"credit card": "credit_card", "gift card": "gift_card", "paypal": "paypal"}
ORIGINAL = re.compile(r"\boriginal\s+(?:form\s+of\s+)?(?:payment|card|method)", re.I)


def methods_named(text: str, methods: dict[str, dict], first_method: str) -> set[str] | None:
    """The customer's payment methods that fit the words. None if the text names no method."""
    low = text.lower()
    tests = []
    if m := METHOD_ID.search(text):
        tests.append(lambda i, _: i.lower() == m[0].lower())
    if e := ENDING.search(text):
        digits = e[1] or e[2]
        tests.append(lambda i, x: (x.get("last_four") or i).endswith(digits) or i.endswith(digits))
    for word, brand in BRANDS.items():
        if re.search(rf"\b{word}\b", low):
            tests.append(lambda _, x, brand=brand: x.get("brand") == brand)
    for word, kind in KINDS.items():
        if re.search(rf"\b{word}s?\b", low):
            tests.append(lambda _, x, kind=kind: x["source"] == kind)
    if ORIGINAL.search(text):
        tests.append(lambda i, _: i == first_method)
    if not tests:
        return None
    return {i for i, x in methods.items() if all(test(i, x) for test in tests)}
