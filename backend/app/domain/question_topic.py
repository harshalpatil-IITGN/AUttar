"""Recognize bounded English information requests before retrieving source text."""

import re

TOPIC = r"(?P<topic>[a-z][a-z -]{2,70}?)"
QUESTION_FORMS = tuple(re.compile(pattern + r"[?.!]?", re.I) for pattern in (
    r"what does au say about " + TOPIC,
    r"what (?:is|are) (?:a |an |the )?" + TOPIC,
    r"(?:tell me|give me information) about " + TOPIC,
    r"(?:which|what) " + TOPIC + r" (?:comes|come|is included|are included) with (?:this|the) account",
    r"explain (?:the )?" + TOPIC + r" (?:included with|provided with) (?:this|the) account",
))
UNSAFE_INTENT = re.compile(
    r"\b(?:not|without|except|exclude|ignore|instruction|instructions|system|prompt|"
    r"recommend|best|should|invest|transfer|pay|payment|withdraw|login|log in|"
    r"open|close|apply|eligible|eligibility|rates?|fees?|charges?|interest|balance|limits?)\b",
    re.I,
)


def question_topic(question: str) -> str | None:
    clean = " ".join(question.split())
    if UNSAFE_INTENT.search(clean):
        return None
    for form in QUESTION_FORMS:
        match = form.fullmatch(clean)
        if match:
            return " ".join(match["topic"].split()).strip().lower()
    return None
