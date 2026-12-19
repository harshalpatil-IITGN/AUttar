"""Redact credentials and identifier-like values while retaining public quantities."""

from dataclasses import dataclass
import re
from unicodedata import category, normalize

EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")
DIGIT_RUN = re.compile(r"\d(?:[\s,.()+/\-]*\d)*")
SENSITIVE_LABEL = re.compile(
    r"\b(?:otp|one[\s-]+time (?:pin|password|code)|pin|cvv|cvc|aadhaar|aadhar|"
    r"account[\s-]+(?:number|no)|card[\s-]+(?:number|no)|password|passcode)\b"
    r"|ओटीपी|पासवर्ड|पिन\b|सीवीवी|आधार|खाता\s*(?:संख्या|नंबर)|ઓટીપી|પાસવર્ડ|પિન|આધાર|ખાતા\s*નંબર",
    re.I,
)
# Only explicitly recognizable public quantities can retain longer digit runs.
QUANTITY_AFTER = re.compile(
    r"^\s*(?:%|(?:[-–]\s*)?(?:years?|yrs?|months?|days?|weeks?|hours?|wheeler|"
    r"percent(?:age)?|p\s*\.?\s*a\.?\b|rupees?|inr|lakhs?|crores?|thousand|"
    r"वर्ष|साल|महीने?|दिन|प्रतिशत|रुपये|रुपए|वर्षे|महिने?|दिवस|टक्के|"
    r"વર્ષ|મહિના|દિવસ|ટકા|રૂપિયા)(?!\w))", re.I)
QUANTITY_BEFORE = re.compile(r"(?:₹|\b(?:rs\.?|inr|rupees?)\s*)\s*$", re.I)
PUBLIC_NUMERIC = re.compile(r"\d+(?:,\d+)*(?:\.\d+)?\Z")


@dataclass(frozen=True)
class MaskedInput:
    text: str
    sensitive: bool


def mask_question(raw: str) -> MaskedInput:
    clean = "".join(char for char in normalize("NFKC", raw) if category(char) != "Cf")
    text, emails = EMAIL.subn("[MASKED]", clean)
    labelled = bool(SENSITIVE_LABEL.search(text))
    redacted = bool(emails or '[MASKED]' in text or '[hidden]' in text)

    def number(match):
        nonlocal redacted
        value = match.group()
        digits = sum(char.isdecimal() for char in value)
        explicit_quantity = (QUANTITY_BEFORE.search(text[:match.start()])
                             or QUANTITY_AFTER.search(text[match.end():]))
        public_app_name = (value == '0101' and re.search(r'\bAU\s*$', text[:match.start()], re.I))
        # Never retain long identifier-shaped sequences or separated codes.
        if (not labelled and PUBLIC_NUMERIC.fullmatch(value) and digits <= 8
                and (digits <= 2 or explicit_quantity or public_app_name)):
            return value
        redacted = True
        return '[MASKED]'

    text = DIGIT_RUN.sub(number, text)
    # Free-form passwords and other credential values may contain letters.
    if labelled:
        text = re.sub(r"(?i)(\b(?:password|passcode|one[\s-]+time (?:password|code)|otp|pin|cvv|cvc)\b\s*(?:is\s+|[:=]\s*))[^\s,;]+",
                      r"\1[MASKED]", text)
    return MaskedInput(text=text, sensitive=redacted or labelled)
