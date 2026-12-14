"""Bind a displayed number to reviewed evidence for the same product and attribute."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
import re
from typing import Literal, Mapping, Sequence
from unicodedata import decimal, normalize

Unit = Literal["INR", "%", "date"]
Number = Decimal | date

SIGNALS = re.compile(
    r"[\d%₹$€£]|\b(?:inr|rs|rupees?|percent|lakh|lakhs|lac|lacs|crore|crores|"
    r"hundred|thousand|million|billion|zero|one|two|three|four|five|six|seven|eight|nine|ten|"
    r"eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)\b"
    r"|लाख|करोड़|प्रतिशत|रुपये", re.I,
)
GROUPED = re.compile(
    r"(?:[0-9]+|[0-9]{1,3}(?:,[0-9]{3})+|[0-9]{1,2}(?:,[0-9]{2})+,[0-9]{3})(?:\.[0-9]+)?"
)
MONEY = re.compile(
    r"(?:(?:₹|inr|rs\.?|rupees?|रु\.?|रुपये)\s*)?"
    r"([0-9.,]+)\s*(lakh|lakhs|lac|lacs|crore|crores|लाख|करोड़)?"
    r"(?:\s*(?:inr|rupees?|रुपये))?"
)
PERCENT = re.compile(r"([0-9.,]+)\s*(?:%|per\s+cent|percent|प्रतिशत)?")
SCALES = {
    "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000, "लाख": 100_000,
    "crore": 10_000_000, "crores": 10_000_000, "करोड़": 10_000_000,
}


@dataclass(frozen=True)
class NumberClaim:
    product: str
    attribute: str
    unit: Unit
    value: str
    source_ids: tuple[str, ...]


@dataclass(frozen=True)
class ReviewedNumber:
    product: str
    attribute: str
    unit: Unit
    source_id: str
    source_value: str
    review_state: str


def contains_number(text: str) -> bool:
    return bool(SIGNALS.search(normalize("NFKC", text)))


def _decimal(text: str) -> Decimal:
    if not GROUPED.fullmatch(text):
        raise ValueError("Invalid numeral grouping")
    return Decimal(text.replace(",", ""))


def _as_date(text: str) -> date:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        return date.fromisoformat(text)
    if match := re.fullmatch(r"(\d{1,2})([/\-])(\d{1,2})\2(\d{4})", text):
        return date(int(match[4]), int(match[3]), int(match[1]))
    raise ValueError("Unsupported date format")


def normalize_number(value: str, unit: Unit) -> tuple[Number, ...]:
    text = "".join(str(digit) if (digit := decimal(char, None)) is not None else char
                   for char in normalize("NFKC", value)).strip().casefold()
    if unit == "date":
        values = tuple(_as_date(part) for part in re.split(r"\s+to\s+", text))
    else:
        parts = re.split(r"\s*(?:[-–—]|\s+to\s+)\s*", text)
        if len(parts) > 2:
            raise ValueError("Expected a scalar or two range bounds")
        if unit == "INR":
            matches = [MONEY.fullmatch(part) for part in parts]
            if any(match is None for match in matches):
                raise ValueError("Expected an INR amount")
            common_scale = SCALES.get(matches[-1][2], 1)
            values = tuple(
                _decimal(match[1]) * SCALES.get(match[2], common_scale) for match in matches
            )
        elif unit == "%":
            matches = [PERCENT.fullmatch(part) for part in parts]
            if any(match is None for match in matches):
                raise ValueError("Expected a percentage")
            values = tuple(_decimal(match[1]) for match in matches)
        else:
            raise ValueError("Unsupported numeric unit")
    if len(values) > 2 or len(values) == 2 and values[0] > values[1]:
        raise ValueError("Invalid range")
    return values


def verify_number(
    claim: NumberClaim, chunks: Mapping[str, str], facts: Sequence[ReviewedNumber]
) -> bool:
    """Accept only a unique authoritative value whose reviewed literal is in a cited chunk."""
    if not claim.source_ids or any(source_id not in chunks for source_id in claim.source_ids):
        return False
    evidence = set()
    invalid_evidence = False
    try:
        expected = normalize_number(claim.value, claim.unit)
        for fact in facts:
            if (
                fact.review_state != "authoritative" or fact.source_id not in claim.source_ids
                or (fact.product, fact.attribute, fact.unit) != (claim.product, claim.attribute, claim.unit)
            ):
                continue
            # Whole-value boundaries prevent matching 7% inside 17% or 100 inside 1,100.
            literal = re.escape(fact.source_value)
            if not literal or not re.search(
                r"(?<![\w.,])" + literal + r"(?!\w|[.,]\d)", chunks[fact.source_id]
            ):
                invalid_evidence = True
                continue
            evidence.add(normalize_number(fact.source_value, fact.unit))
    except ValueError:
        return False
    return not invalid_evidence and evidence == {expected}
