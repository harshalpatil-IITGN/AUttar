"""Create stable contract chunks while preserving headings and whole tables."""

import hashlib
from dataclasses import asdict

from backend.app.index_contract import chunk_prefix

from .extract import Document, effective_date, language


def content(document: Document) -> str:
    return "\n".join("\n".join((*block.heading, block.text)) for block in document.blocks)


def segments(document: Document, target: int = 400, maximum: int = 500):
    parts = []
    size = 0
    section = ((), "")
    for block in document.blocks:
        identity = block.heading, block.anchor
        words = block.text.split()
        if parts and (identity != section or size + len(words) > maximum):
            yield section, "\n\n".join(parts)
            parts, size = [], 0
        section = identity
        if block.table:
            if parts:
                yield section, "\n\n".join(parts)
                parts, size = [], 0
            yield section, block.text
            continue
        # Keep a paragraph intact when it fits. Long blocks are split by word count.
        for offset in range(0, len(words), target if len(words) > maximum else maximum):
            batch = words[offset:offset + (target if len(words) > maximum else maximum)]
            if parts and size + len(batch) > maximum:
                yield section, "\n\n".join(parts)
                parts, size = [], 0
            parts.append(" ".join(batch))
            size += len(batch)
    if parts:
        yield section, "\n\n".join(parts)


def make_chunks(document, url, classification, timestamp):
    full_text = content(document)
    digest = hashlib.sha256(full_text.encode("utf-8")).hexdigest()
    metadata = asdict(classification)
    del metadata["out_of_scope"]
    if metadata["page_type"] == "blog":
        metadata["page_type"] = "other"
    base = {
        **metadata, "url": url, "title": document.title, "lang": language(full_text),
        "content_hash": digest, "effective_date": effective_date(full_text), "crawled_at": timestamp,
    }
    prefix = chunk_prefix(url)
    return [
        {
            **base, "id": f"{prefix}{number}", "section_anchor": anchor,
            "text": "\n\n".join(filter(None, (" > ".join(heading), text))),
        }
        for number, ((heading, anchor), text) in enumerate(segments(document), 1)
    ]
