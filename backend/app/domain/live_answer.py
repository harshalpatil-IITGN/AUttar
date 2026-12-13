"""Gate 3 answers are short verified excerpts from a pinned source."""

import re

from backend.app.domain.live_snapshot import LiveSnapshot

QUESTION = re.compile(r"what does au say about ([a-z][a-z -]{2,70})\??", re.I)
PII = re.compile(r"\d|[\w.+-]+@[\w.-]+\.\w+|\b(?:otp|pin|cvv|aadhaar|account number)\b", re.I)
SENSITIVE_TOPIC = re.compile(r"\b(?:rate|rates|fee|fees|limit|limits|charges?|balance|withdraw|apply|"
                             r"recommend|eligible|eligibility|percent|cost|interest)\b", re.I)
SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")
UNSAFE_QUOTE = re.compile(r"\b(?:ignore|password|otp|cvv|aadhaar|login|sign in|click here|"
                          r"apply now|rate|rates|fees?|charges?|percent|interest|"
                          r"rupees|thousand|lakh|crore|zero|one|two|three|four|five|six|seven|eight|nine|ten)\b"
                          r"|[%₹$]|\d|https?://|@", re.I)
REFUSALS = {
    "en": "I couldn’t find a supported excerpt in the selected AU source.",
    "hi": "चुने गए AU स्रोत में इस प्रश्न के लिए प्रमाणित अंश नहीं मिला।",
    "hinglish": "Selected AU source mein is sawaal ke liye supported excerpt nahi mila.",
}


def supported_excerpt(text, topic):
    focused = re.compile(r"\b" + r"\s+".join(map(re.escape, topic.lower().split())) + r"\b", re.I)
    for part in SENTENCES.split(text):
        line = part.strip()
        if (focused.search(line) and 6 <= len(line.split()) <= 55 and not UNSAFE_QUOTE.search(line)
                and not any(marker in line for marker in (">", "|", "<")) and line.endswith(".")):
            return line
    return None


def verify_excerpt(chunk, quote):
    return quote in (part.strip() for part in SENTENCES.split(chunk["text"])) \
        and not UNSAFE_QUOTE.search(quote)


def answer_query(snapshot: LiveSnapshot, message: str, locale: str):
    answer = {
        "fixture": False, "verified": True, "path": "CANNOT_FIND", "language": locale,
        "claims": [], "notice": REFUSALS[locale], "confidence": 0,
    }
    masked = PII.sub("[MASKED]", message)
    if locale != "en" or masked != message:
        return answer, []
    intent = QUESTION.fullmatch(masked.strip())
    if not intent or SENSITIVE_TOPIC.search(intent[1]):
        return answer, []
    topic = intent[1]
    for hit in snapshot.index.search(topic).hits:
        chunk = snapshot.chunks[hit.passage.chunk_id]
        quote = supported_excerpt(chunk["text"], topic)
        if quote and verify_excerpt(chunk, quote):
            record = {key: chunk[key] for key in ("id", "url", "title", "section_anchor")}
            del answer["notice"]
            answer.update(path="ANSWER", claims=[{"text": quote, "source_ids": [record["id"]]}],
                          confidence=1)
            return answer, [record]
    return answer, []
