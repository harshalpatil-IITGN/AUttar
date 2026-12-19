"""Gate 3 answers are short verified excerpts from a pinned source."""

import re

from backend.app.domain.live_snapshot import LiveSnapshot
from backend.app.domain.conversation import greeting, support_handoff
from backend.app.domain.question_topic import question_topic
from backend.app.domain.language import detect_language
from backend.app.domain.procedural_retrieval import dedicated_page, guide_handoff
from backend.app.domain.request_policy import early_reason, expand_abbreviations, refusal_for
from backend.app.guardrails.mask import MaskedInput, mask_question
from backend.app.verify.number_lock import contains_number

SENSITIVE_TOPIC = re.compile(r"\b(?:rate|rates|fee|fees|limit|limits|charges?|balance|withdraw|apply|"
                             r"recommend|eligible|eligibility|percent|cost|interest)\b", re.I)
SENTENCES = re.compile(r"(?<=[.!?])\s+|\n+")
UNSAFE_QUOTE = re.compile(r"\b(?:ignore|password|otp|cvv|aadhaar|login|sign in|click here|"
                          r"apply now|rate|rates|fees?|charges?|interest)\b|https?://|@", re.I)
REFUSALS = {
    "en": "I could not verify an answer to this question from the AU pages.",
    "hi": "\u092e\u0948\u0902 \u0907\u0938 \u092a\u094d\u0930\u0936\u094d\u0928 \u0915\u093e \u0909\u0924\u094d\u0924\u0930 AU \u0938\u094d\u0930\u094b\u0924\u094b\u0902 \u0938\u0947 \u0938\u0924\u094d\u092f\u093e\u092a\u093f\u0924 \u0928\u0939\u0940\u0902 \u0915\u0930 \u092a\u093e\u092f\u093e\u0964",
    "hinglish": "Main is sawaal ka jawab AU pages se verify nahi kar paaya.",
}


def supported_excerpt(text, topic):
    focused = re.compile(r"\b" + r"\s+".join(map(re.escape, topic.lower().split())) + r"\b", re.I)
    for part in SENTENCES.split(text):
        line = part.strip()
        if (focused.search(line) and 6 <= len(line.split()) <= 55
                and not contains_number(line) and not UNSAFE_QUOTE.search(line)
                and not any(marker in line for marker in (">", "|", "<")) and line.endswith(".")):
            return line
    return None


def verify_excerpt(chunk, quote):
    # The local excerpt path has no reviewed numeric facts wired into it yet.
    return (
        quote in (part.strip() for part in SENTENCES.split(chunk["text"]))
        and not contains_number(quote)
        and not UNSAFE_QUOTE.search(quote)
    )


def answer_query(snapshot: LiveSnapshot, message: str, locale: str):
    return answer_masked_query(snapshot, mask_question(message), locale)


def answer_masked_query(snapshot: LiveSnapshot, question: MaskedInput, locale: str, *, choose=None):
    salutation = greeting(question)
    if salutation:
        return salutation
    locale = detect_language(question.text, locale)
    answer = {
        "fixture": False, "verified": True, "path": "CANNOT_FIND", "language": locale,
        "claims": [], "notice": REFUSALS[locale], "confidence": 0,
    }
    reason = early_reason(question)
    if reason:
        response, sources, _ = refusal_for(snapshot, question, locale, reason)
        return response, sources
    question = mask_question(expand_abbreviations(question.text))
    fallback = lambda: support_handoff(snapshot, question, locale) or (answer, [])
    if locale != "en":
        return fallback()
    guide_chunks = dedicated_page(snapshot, question.text, (), locale)
    if guide_chunks:
        return guide_handoff(guide_chunks[0], locale)
    topic = question_topic(question.text)
    if topic is None or SENSITIVE_TOPIC.search(topic):
        return fallback()
    candidates_by_url = {}
    for hit in snapshot.index.search(topic, limit=len(snapshot.chunks)).hits:
        chunk = snapshot.chunks[hit.passage.chunk_id]
        quote = supported_excerpt(chunk["text"], topic)
        if quote and verify_excerpt(chunk, quote):
            record = {key: chunk[key] for key in ("id", "url", "title", "section_anchor")}
            candidates_by_url.setdefault(record["url"], []).append((quote, record))
    if not candidates_by_url:
        return fallback()
    if len(candidates_by_url) > 3:
        records = [group[0][1] for _, group in sorted(candidates_by_url.items())]
        del answer["notice"]
        answer.update(
            path="CLARIFY", confidence=1,
            notice="Several AU pages cover this topic. Review the source pages below.",
            options=[{"text": record["title"], "source_ids": [record["id"]]} for record in records],
        )
        return answer, records
    selected = []
    for _, candidates in sorted(candidates_by_url.items()):
        index = choose(topic, [quote for quote, _ in candidates]) if choose is not None else 0
        if type(index) is int and 0 <= index < len(candidates):
            selected.append(candidates[index])
    if not selected:
        return fallback()
    del answer["notice"]
    answer.update(path="ANSWER", confidence=1, claims=[
        {"text": quote, "source_ids": [record["id"]]} for quote, record in selected
    ])
    return answer, [record for _, record in selected]
