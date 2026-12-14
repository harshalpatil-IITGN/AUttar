"""Restrict the local answer path to questions without sensitive input."""

from dataclasses import dataclass
import re
from unicodedata import category, normalize

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
DIGIT_RUN = re.compile(r"\d(?:[\s,.()+/\-]*\d)*")
SENSITIVE_LABEL = re.compile(
    r"\b(?:otp|one[\s-]+time (?:pin|password|code)|pin|cvv|cvc|aadhaar|aadhar|"
    r"account[\s-]+(?:number|no)|card[\s-]+(?:number|no)|password|passcode)\b",
    re.I,
)


@dataclass(frozen=True)
class MaskedInput:
    text: str
    sensitive: bool


def mask_question(raw: str) -> MaskedInput:
    clean = "".join(char for char in normalize("NFKC", raw) if category(char) != "Cf")
    text, emails = EMAIL.subn("[MASKED]", clean)
    text, digit_runs = DIGIT_RUN.subn("[MASKED]", text)
    return MaskedInput(text=text, sensitive=bool(emails or digit_runs or SENSITIVE_LABEL.search(text)))
