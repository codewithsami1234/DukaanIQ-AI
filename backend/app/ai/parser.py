"""Rule-based Roman Urdu and English transaction parser.

Extracted numbers are taken only from the user's text. Missing money, quantity,
or party fields stay empty and produce a clarification instead of a guess.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal

from app.core.money import millis_decimal, paisa_decimal, qty_to_millis, rupees_to_paisa

URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
URDU_WORDS = {
    "آج": " aaj ",
    "کل": " kal ",
    "بیچی": " bechi ",
    "بیچا": " becha ",
    "بکی": " biki ",
    "بکا": " bika ",
    "ادھار": " udhaar ",
    "اُدھار": " udhaar ",
    "خریدا": " khareed ",
    "خریدی": " khareed ",
    "روپے": " rupay ",
    "روپیہ": " rupay ",
    "بل": " bill ",
    "خرچ": " kharcha ",
}

UNIT_MAP = {
    "kilo": "kg",
    "kg": "kg",
    "kilogram": "kg",
    "kilograms": "kg",
    "gram": "gram",
    "grams": "gram",
    "liter": "litre",
    "litre": "litre",
    "liters": "litre",
    "litres": "litre",
    "dozen": "dozen",
    "bottle": "bottle",
    "bottles": "bottle",
    "packet": "packet",
    "packets": "packet",
    "piece": "piece",
    "pieces": "piece",
    "pcs": "piece",
    "pack": "pack",
    "packs": "pack",
}

NAME_STOP = {
    "ki", "ke", "ka", "ko", "mein", "me", "main", "rupay", "rupee", "rupees", "rs", "pkr",
    "for", "at", "the", "of", "aaj", "kal", "parson", "parso", "today", "yesterday", "shop",
    "biki", "bika", "bechi", "becha", "sold", "sale", "purchase", "purchased", "khareed",
    "kharid", "bought", "udhaar", "udhar", "qarz", "credit", "bill", "pay", "paid",
}

BLOCKED_CUSTOMERS = {
    "shop", "aaj", "kal", "maine", "humne", "usne", "unhon", "kis", "ye", "yeh", "woh", "wo",
    "today", "yesterday", "customer",
}

ROMAN_MARKERS = (
    "aaj", "rupay", "biki", "bechi", "becha", "udhaar", "udhar", "khareed", "kharid",
    "kharcha", "bijli", "liye", "kiye", "kiya", "wapis", "wapas", "mein", "qarz",
)


@dataclass
class DraftItem:
    product_name: str
    quantity_millis: int
    unit: str
    line_total_paisa: int
    product_id: int | None = None
    matched: bool = False


@dataclass
class Draft:
    recognized: bool
    needs_clarification: bool
    clarification: str | None
    type: str | None
    customer_name: str | None
    customer_id: int | None
    occurred_on: date | None
    date_assumed: bool
    description: str
    items: list[DraftItem] = field(default_factory=list)
    amount_paisa: int | None = None
    notes: list[str] = field(default_factory=list)
    language: str = "english"
    provider: str = "local"
    subject_name: str | None = None

    def to_dict(self) -> dict:
        return {
            "recognized": self.recognized,
            "needs_clarification": self.needs_clarification,
            "clarification": self.clarification,
            "type": self.type,
            "customer_name": self.customer_name,
            "customer_id": self.customer_id,
            "occurred_on": self.occurred_on.isoformat() if self.occurred_on else None,
            "date_assumed": self.date_assumed,
            "description": self.description,
            "items": [
                {
                    "product_name": item.product_name,
                    "product_id": item.product_id,
                    "matched": item.matched,
                    "quantity_millis": item.quantity_millis,
                    "unit": item.unit,
                    "line_total_paisa": item.line_total_paisa,
                }
                for item in self.items
            ],
            "amount_paisa": self.amount_paisa,
            "notes": self.notes,
            "language": self.language,
            "provider": self.provider,
        }


def detect_language(text: str) -> str:
    if re.search(r"[\u0600-\u06FF]", text):
        return "urdu"
    lowered = f" {text.lower()} "
    if any(f" {marker} " in lowered or marker in lowered for marker in ROMAN_MARKERS):
        return "roman_urdu"
    return "english"


def normalize(text: str) -> str:
    value = text.strip()
    for source, target in URDU_WORDS.items():
        value = value.replace(source, target)
    value = value.translate(URDU_DIGITS).lower()
    value = value.replace("’", "'")
    value = re.sub(r"(?<=\d),(?=\d)", "", value)
    value = re.sub(r"[^\w\s./+-]", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def _title_name(name: str) -> str:
    return " ".join(part.capitalize() for part in name.split())


def _clean_name(name: str) -> str:
    parts = [part for part in name.split() if part not in NAME_STOP and part not in UNIT_MAP]
    while parts and parts[0] in {"aaj", "kal", "shop"}:
        parts.pop(0)
    return " ".join(parts).strip()


def _split_trailing_unit(name: str, unit: str | None) -> tuple[str, str]:
    parts = name.split()
    if parts and parts[-1] in UNIT_MAP:
        unit = UNIT_MAP[parts[-1]]
        parts = parts[:-1]
    cleaned = _clean_name(" ".join(parts))
    return _title_name(cleaned) if cleaned else "", unit or "piece"


PATTERNS = [
    re.compile(
        r"(?P<qty>\d+(?:\.\d+)?)\s+(?P<unit>kilo|kg|kilogram|kilograms|gram|grams|liter|litre|liters|litres|dozen|packet|packets|bottle|bottles|piece|pieces|pack|packs)\s+(?P<name>[a-z][a-z0-9 ]*?)\s+(?P<amt>\d+(?:\.\d+)?)"
    ),
    re.compile(
        r"(?P<qty>\d+(?:\.\d+)?)\s+(?P<name>[a-z][a-z0-9 ]*?)\s+(?P<unit>bottles|bottle|packets|packet|pieces|piece|pcs|packs|pack)\s+(?P<amt>\d+(?:\.\d+)?)"
    ),
    re.compile(
        r"(?:sold|purchased|bought)\s+(?P<qty>\d+(?:\.\d+)?)\s+(?:(?P<unit>kilo|kg|kilogram|kilograms|gram|grams|liter|litre|liters|litres|dozen|packet|packets|bottle|bottles|piece|pieces|pack|packs)\s+)?(?P<name>[a-z][a-z0-9 ]*?)\s+for\s+(?:(?:rs|rupees|rupee|rupay|pkr)\s+)?(?P<amt>\d+(?:\.\d+)?)"
    ),
    re.compile(
        r"(?P<qty>\d+(?:\.\d+)?)\s+(?P<name>[a-z][a-z0-9 ]*?)\s+(?P<amt>\d+(?:\.\d+)?)"
    ),
]


def _extract_items(clause: str) -> list[DraftItem]:
    occupied: list[tuple[int, int]] = []
    found: list[tuple[int, DraftItem]] = []
    for pattern in PATTERNS:
        for match in pattern.finditer(clause):
            span = match.span()
            if any(not (span[1] <= start or span[0] >= end) for start, end in occupied):
                continue
            raw_name = match.group("name")
            unit = match.groupdict().get("unit")
            name, unit_name = _split_trailing_unit(raw_name, UNIT_MAP.get(unit) if unit else None)
            if not name or name.casefold() in NAME_STOP:
                continue
            occupied.append(span)
            found.append(
                (
                    span[0],
                    DraftItem(
                        product_name=name,
                        quantity_millis=qty_to_millis(match.group("qty")),
                        unit=unit_name,
                        line_total_paisa=rupees_to_paisa(match.group("amt")),
                    ),
                )
            )
    found.sort(key=lambda pair: pair[0])
    return [item for _, item in found]


def _detect_types(text: str) -> list[str]:
    found: list[str] = []
    checks = [
        ("repayment", r"\b(wapas|wapis|wasool|repaid|repayment|repay|received|receive)\b"),
        ("credit", r"\b(udhaar|udhar|qarz|credit)\b"),
        ("purchase", r"\b(purchase|purchased|bought|khareed\w*|kharid\w*)\b"),
        ("expense", r"\b(bill|kharcha|expense|expenses|paid)\b|\bpay kiya\b|\bpay ki\b"),
        ("sale", r"\b(sold|sale|bik\w*|bech\w*)\b"),
    ]
    for name, pattern in checks:
        if re.search(pattern, text):
            found.append(name)
    return found


def _primary_type(types: list[str]) -> str | None:
    order = ["repayment", "credit", "purchase", "expense", "sale"]
    for name in order:
        if name in types:
            return name
    return None


# Spoken amounts the parser is willing to read. Each word is explicit; nothing else is guessed.
NUMBER_WORDS = {
    "aadha": Decimal("0.5"),
    "adha": Decimal("0.5"),
    "half": Decimal("0.5"),
    "ek": Decimal("1"),
    "one": Decimal("1"),
    "do": Decimal("2"),
    "two": Decimal("2"),
    "teen": Decimal("3"),
    "three": Decimal("3"),
    "char": Decimal("4"),
    "chaar": Decimal("4"),
    "four": Decimal("4"),
    "paanch": Decimal("5"),
    "panch": Decimal("5"),
    "five": Decimal("5"),
    "chhe": Decimal("6"),
    "che": Decimal("6"),
    "six": Decimal("6"),
    "saat": Decimal("7"),
    "sat": Decimal("7"),
    "seven": Decimal("7"),
    "aath": Decimal("8"),
    "ath": Decimal("8"),
    "eight": Decimal("8"),
    "nau": Decimal("9"),
    "nine": Decimal("9"),
    "das": Decimal("10"),
    "ten": Decimal("10"),
}
_NUMBER_ALTS = "|".join(sorted(NUMBER_WORDS, key=len, reverse=True))
_MULTIPLIER = re.compile(rf"\b({_NUMBER_ALTS})\s+(sau|hundred|hazaar|hazar|thousand)\b")
_NUMBER_WORD = re.compile(rf"\b({_NUMBER_ALTS})\b")
_AMBIGUOUS_CHOICE = re.compile(r"\b(?:\d+(?:\.\d+)?|" + _NUMBER_ALTS + r")\s+(?:ya|or)\s+(?:\d+(?:\.\d+)?|" + _NUMBER_ALTS + r")\b")


def _spell_numbers(text: str) -> str:
    """Replace known number words so the existing quantity patterns can read them."""

    def multiplier(match: re.Match[str]) -> str:
        base = NUMBER_WORDS[match.group(1)]
        factor = 100 if match.group(2) in {"sau", "hundred"} else 1000
        return str(int(base * factor))

    def word(match: re.Match[str]) -> str:
        following = match.string[match.end() :].lstrip()
        if following.startswith(("ne ", "ko ", "from ")):
            return match.group(1)
        value = NUMBER_WORDS[match.group(1)]
        return format(value, "f")

    replaced = _MULTIPLIER.sub(multiplier, text)
    return _NUMBER_WORD.sub(word, replaced)


def grounded_numbers(text: str) -> set[Decimal]:
    """Digits and known number words actually written in the message."""
    normalized = normalize(text)
    found = {Decimal(token) for token in re.findall(r"\d+(?:\.\d+)?", normalized)}
    occupied: list[tuple[int, int]] = []
    for match in _MULTIPLIER.finditer(normalized):
        base = NUMBER_WORDS[match.group(1)]
        factor = 100 if match.group(2) in {"sau", "hundred"} else 1000
        found.add(base * factor)
        occupied.append(match.span())
    for match in _NUMBER_WORD.finditer(normalized):
        if any(not (match.end() <= start or match.start() >= end) for start, end in occupied):
            continue
        found.add(NUMBER_WORDS[match.group(1)])
    return found


def _extract_amount(clause: str) -> int | None:
    currency_hits = re.findall(r"(\d+(?:\.\d+)?)\s*(?:rupay|rupees|rupee|rs|pkr)\b", clause)
    if len(currency_hits) == 1:
        return rupees_to_paisa(currency_hits[0])
    if len(currency_hits) > 1:
        return None
    bare = re.findall(r"\d+(?:\.\d+)?", clause)
    if len(bare) == 1:
        return rupees_to_paisa(bare[0])
    return None


def _customer_mentions(text: str) -> list[str]:
    """Every distinct person named with ne, plus ko when the sentence is about udhaar."""
    found: list[str] = []

    def add(raw: str) -> None:
        name = _title_name(raw.strip())
        if not name or name.casefold() in BLOCKED_CUSTOMERS or name.casefold() in NAME_STOP:
            return
        if name.casefold() not in {item.casefold() for item in found}:
            found.append(name)

    for raw in re.findall(r"\b([a-z][a-z]{1,20}(?:\s+[a-z][a-z]{1,20})?)\s+ne\b", text):
        add(raw)
    if re.search(r"\b(?:udhaar|udhar|qarz|credit)\b", text):
        for raw in re.findall(r"\b([a-z][a-z]{1,20})\s+ko\b", text):
            add(raw)
    if re.search(r"\b(?:received|receive|wasool|wasooli|repaid|repayment|repay|wapas|wapis)\b", text):
        for raw in re.findall(r"\bfrom\s+([a-z][a-z]{1,20})\b", text):
            add(raw)
    return found


def _extract_customer(text: str) -> str | None:
    match = re.search(r"\b([a-z][a-z]{1,20}(?:\s+[a-z][a-z]{1,20})?)\s+ne\b", text)
    if not match and re.search(r"\b(?:udhaar|udhar|qarz|credit)\b", text):
        match = re.search(r"\b([a-z][a-z]{1,20})\s+ko\b", text)
    if not match and re.search(r"\b(?:received|receive|wasool|wasooli|repaid|repayment|repay|wapas|wapis)\b", text):
        match = re.search(r"\bfrom\s+([a-z][a-z]{1,20})\b", text)
    if not match:
        match = re.search(r"\bcustomer\s+([a-z][a-z]{1,20}(?:\s+[a-z][a-z]{1,20})?)\b", text)
    if not match:
        return None
    name = _title_name(match.group(1).strip())
    if name.casefold() in BLOCKED_CUSTOMERS:
        return None
    return name


def _expense_label(clause: str) -> str | None:
    match = re.search(r"([a-z][a-z ]{0,40}?)\s+bill\b", clause)
    if not match:
        match = re.search(r"([a-z][a-z ]{0,40}?)\s+kharcha\b", clause)
    if not match:
        return None
    label = re.sub(r"^(shop\s+ka\s+|shop\s+|ka\s+)", "", match.group(1).strip())
    label = _clean_name(label)
    return _title_name(label) if label else None


def _extract_date(text: str, current: date) -> tuple[date, bool]:
    iso = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", text)
    if iso:
        try:
            return date(int(iso.group(1)), int(iso.group(2)), int(iso.group(3))), False
        except ValueError:
            pass
    local = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b", text)
    if local:
        try:
            return date(int(local.group(3)), int(local.group(2)), int(local.group(1))), False
        except ValueError:
            pass
    if re.search(r"\b(aaj|today)\b", text):
        return current, False
    # "Kal" is always the previous business day here, never tomorrow.
    if re.search(r"\b(kal|yesterday)\b", text):
        return current - timedelta(days=1), False
    if re.search(r"\b(parson|parso)\b", text):
        return current - timedelta(days=2), False
    return current, True


def _message(language: str, english: str, roman: str) -> str:
    if language == "english":
        return english
    return roman


_QTY_UNIT_NAME = re.compile(
    r"(?P<qty>\d+(?:\.\d+)?)(?:\s*)(?P<unit>kilo|kg|kilogram|kilograms|gram|grams|liter|litre|liters|litres|dozen|packet|packets|bottle|bottles|piece|pieces|pcs|pack|packs)\s+(?P<name>[a-z][a-z0-9]+(?:\s+[a-z][a-z0-9]+){0,3})"
)
_QTY_NAME = re.compile(r"(?P<qty>\d+(?:\.\d+)?)\s+(?P<name>[a-z][a-z0-9]+(?:\s+[a-z][a-z0-9]+){0,3})")
_NAME_ONLY = re.compile(r"\b(?:sale|sold)\s+of\s+(?P<name>[a-z][a-z0-9]+(?:\s+[a-z][a-z0-9]+){0,3})")


def _qty_text(millis: int) -> str:
    value = (Decimal(millis) / Decimal(1000)).normalize()
    return format(value, "f")


def _partial_line(text: str) -> tuple[str | None, int | None, str | None]:
    """Read a product mention that is missing a price. Nothing is filled in."""
    quantity = _QTY_UNIT_NAME.search(text)
    if quantity:
        name, unit = _split_trailing_unit(quantity.group("name"), UNIT_MAP.get(quantity.group("unit")))
        if name and name.casefold() not in NAME_STOP:
            return name, qty_to_millis(quantity.group("qty")), unit
    bare = _QTY_NAME.search(text)
    if bare:
        name, unit = _split_trailing_unit(bare.group("name"), None)
        if name and name.casefold() not in NAME_STOP:
            return name, qty_to_millis(bare.group("qty")), unit
    named = _NAME_ONLY.search(text)
    if named:
        name, _unit = _split_trailing_unit(named.group("name"), None)
        if name and name.casefold() not in NAME_STOP:
            return name, None, None
    return None, None, None


def _unrecognized(language: str, description: str) -> Draft:
    return Draft(
        recognized=False,
        needs_clarification=True,
        clarification=_message(
            language,
            "I could not find a sale, purchase, expense, udhaar, or repayment in that message. Please include the amount in rupay.",
            "Is jumle mein sale, purchase, kharcha, udhaar, ya wasooli nahi mili. Meherbani kar ke rupay ki raqam likhein.",
        ),
        type=None,
        customer_name=None,
        customer_id=None,
        occurred_on=None,
        date_assumed=False,
        description=description,
        language=language,
    )


def parse_text(text: str, today: date) -> Draft:
    raw = text.strip()
    language = detect_language(raw)
    if not raw:
        return _unrecognized(language, "")
    normalized = normalize(raw)
    if not normalized:
        return _unrecognized(language, raw)

    mentions = _customer_mentions(normalized)
    if len(mentions) > 1 or _AMBIGUOUS_CHOICE.search(normalized):
        if len(mentions) > 1:
            listed = ", ".join(mentions)
            english = f"I found more than one customer ({listed}). Enter one customer at a time."
            roman = f"Is jumle mein ek se zyada customer hain ({listed}). Ek customer ki transaction alag likhein."
        else:
            english = "Which quantity or amount should I use?"
            roman = "Kaun si miqdar ya raqam record karun?"
        return Draft(
            recognized=False,
            needs_clarification=True,
            clarification=_message(language, english, roman),
            type=None,
            customer_name=None,
            customer_id=None,
            occurred_on=None,
            date_assumed=False,
            description=raw,
            language=language,
        )

    occurred_on, date_assumed = _extract_date(normalized, today)
    customer_name = _extract_customer(normalized)
    spelled = _spell_numbers(normalized)
    clauses = [part.strip() for part in re.split(r"\b(?:aur|and)\b|;", spelled) if part.strip()]
    clause_types = [_primary_type(_detect_types(clause)) for clause in clauses]
    present = {item for item in clause_types if item}
    if len(present) > 1:
        return Draft(
            recognized=False,
            needs_clarification=True,
            clarification=_message(
                language,
                "Please enter one transaction type at a time.",
                "Ek dafa mein ek hi qisam ki transaction likhein.",
            ),
            type=None,
            customer_name=customer_name,
            customer_id=None,
            occurred_on=occurred_on,
            date_assumed=date_assumed,
            description=raw,
            language=language,
        )

    full_types = _detect_types(normalized)
    tx_type = next(iter(present)) if present else _primary_type(full_types)
    items: list[DraftItem] = []
    amount: int | None = None
    label: str | None = None
    for clause, clause_type in zip(clauses, clause_types):
        clause_items = _extract_items(clause)
        if clause_items and (clause_type or tx_type) in {"sale", "purchase", "credit"}:
            items.extend(clause_items)
        if amount is None and not clause_items:
            found_amount = _extract_amount(clause)
            if found_amount is not None and (clause_type or tx_type) in {"expense", "credit", "repayment"}:
                amount = found_amount
        found_label = _expense_label(clause)
        if found_label:
            label = found_label

    if tx_type is None:
        draft = _unrecognized(language, raw)
        if re.search(r"[\u0600-\u06FF]", raw):
            draft.clarification = "Urdu script mukammal tor par supported nahi. Roman Urdu mein dobara likhein, maslan: Aaj 10 bread 500 rupay ki bechi."
        return draft

    notes: list[str] = []
    if date_assumed:
        notes.append(
            _message(
                language,
                "No date was mentioned. Today is selected and can be changed before you confirm.",
                "Tareekh nahi likhi gayi. Aaj ki tareekh select hai, confirm se pehle badal sakte hain.",
            )
        )
    elif re.search(r"\bkal\b", normalized):
        notes.append(
            _message(
                language,
                "Kal is recorded as the previous business day.",
                "Kal ko pichla business din mana gaya hai.",
            )
        )

    if tx_type in {"sale", "purchase"} and not items:
        subject, quantity_millis, unit = _partial_line(normalized)
        if subject and quantity_millis is not None:
            shown = f"{_qty_text(quantity_millis)} {unit} {subject}"
            english = (
                f"Selling price is missing for {shown}."
                if tx_type == "sale"
                else f"Purchase price is missing for {shown}."
            )
            roman = f"{shown} ki qeemat missing hai. Rupay ki raqam likhein."
        elif subject:
            english = (
                f"Quantity and selling price are missing for {subject}."
                if tx_type == "sale"
                else f"Quantity and purchase price are missing for {subject}."
            )
            roman = f"{subject} ki miqdar aur qeemat missing hain. Dono likhein, maslan: 5 kilo cheeni 750 rupay."
        else:
            english = "Quantity and price are missing. Include both, for example: 5 kilo cheeni 750 rupay."
            roman = "Miqdar aur qeemat missing hain. Dono likhein, maslan: 5 kilo cheeni 750 rupay."
        return Draft(
            recognized=False,
            needs_clarification=True,
            clarification=_message(language, english, roman),
            type=tx_type,
            customer_name=customer_name,
            customer_id=None,
            occurred_on=occurred_on,
            date_assumed=date_assumed,
            description=raw,
            notes=[note for note in notes if note],
            language=language,
            subject_name=subject,
        )

    if tx_type == "credit" and not items and amount is None:
        return Draft(
            recognized=False,
            needs_clarification=True,
            clarification=_message(
                language,
                "How many rupay of udhaar should I record?",
                "Kitne rupay ka udhaar record karun?",
            ),
            type="credit",
            customer_name=customer_name,
            customer_id=None,
            occurred_on=occurred_on,
            date_assumed=date_assumed,
            description=raw,
            language=language,
        )

    if tx_type in {"credit", "repayment"} and not customer_name:
        return Draft(
            recognized=False,
            needs_clarification=True,
            clarification=_message(
                language,
                "Which customer is this for? Write the name like: Ali ne 500 rupay udhaar liye.",
                "Ye kis customer ke liye hai? Naam likhein, maslan: Ali ne 500 rupay udhaar liye.",
            ),
            type=tx_type,
            customer_name=None,
            customer_id=None,
            occurred_on=occurred_on,
            date_assumed=date_assumed,
            description=raw,
            language=language,
        )

    if tx_type == "repayment" and amount is None:
        return Draft(
            recognized=False,
            needs_clarification=True,
            clarification=_message(
                language,
                "How many rupay were repaid?",
                "Kitne rupay wapas hue?",
            ),
            type="repayment",
            customer_name=customer_name,
            customer_id=None,
            occurred_on=occurred_on,
            date_assumed=date_assumed,
            description=raw,
            language=language,
        )

    if tx_type == "expense" and amount is None and not items:
        return Draft(
            recognized=False,
            needs_clarification=True,
            clarification=_message(
                language,
                "How many rupay was this expense?",
                "Ye kharcha kitne rupay ka tha?",
            ),
            type="expense",
            customer_name=None,
            customer_id=None,
            occurred_on=occurred_on,
            date_assumed=date_assumed,
            description=raw,
            language=language,
        )

    if items:
        amount = sum(item.line_total_paisa for item in items)

    if tx_type == "expense" and label:
        description = f"{label} bill"
    else:
        description = raw

    return Draft(
        recognized=True,
        needs_clarification=False,
        clarification=None,
        type=tx_type,
        customer_name=customer_name,
        customer_id=None,
        occurred_on=occurred_on,
        date_assumed=date_assumed,
        description=description[:500],
        items=items,
        amount_paisa=amount,
        notes=notes,
        language=language,
    )


def number_tokens(text: str) -> set[Decimal]:
    normalized = normalize(text)
    return {Decimal(token) for token in re.findall(r"\d+(?:\.\d+)?", normalized)}


def amounts_are_grounded(text: str, draft: Draft) -> bool:
    """True when every extracted quantity and amount is written in the source text."""
    if not draft.recognized:
        return draft.amount_paisa is None and not draft.items
    tokens = grounded_numbers(text)
    if draft.items:
        for item in draft.items:
            if millis_decimal(item.quantity_millis) not in tokens:
                return False
            if paisa_decimal(item.line_total_paisa) not in tokens:
                return False
        return True
    if draft.amount_paisa is None:
        return False
    return paisa_decimal(draft.amount_paisa) in tokens
