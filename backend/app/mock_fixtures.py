"""Synthetic product content and crawl history used only by the loopback mock."""

import hashlib
import json
from pathlib import Path

from .index_contract import chunk_prefix, index_name

CONTRACTS = Path(__file__).resolve().parents[2] / "contracts"
CHAT = json.loads((CONTRACTS / "examples" / "chat.json").read_text(encoding="utf-8"))
PATHS = json.loads((CONTRACTS / "path.schema.json").read_text(encoding="utf-8"))["enum"]
FIXTURE = {"fixture": True}
ORIGIN = "https://au-example.invalid"
TIME = "2026-12-13T06:30:00Z"


def source(page, title):
    url = f"{ORIGIN}/{page}"
    return {"id": chunk_prefix(url) + "1", "url": url, "title": title, "section_anchor": "overview"}


def cited(text, entry):
    return {"text": text, "source_ids": [entry["id"]]}


def chat_scenario(path, locale):
    copy = CHAT[locale]
    savings, deposit, help_desk = [
        source(page, title)
        for page, title in zip(("savings", "fixed-deposit", "help"), copy["titles"], strict=True)
    ]
    answer = {
        **FIXTURE, "verified": True, "path": path, "language": locale, "claims": [], "confidence": 0.9
    }
    claims = dict(zip(PATHS, copy["claims"], strict=True))
    followups = [copy["followup"]]
    if path == "ANSWER":
        answer["claims"] = [cited(claims[path], savings)]
        sources = [savings]
    elif path == "GUIDE":
        answer["claims"] = [cited(claims[path], deposit)]
        sources = [deposit]
    elif path == "CLARIFY":
        answer["notice"] = claims[path]
        answer["options"] = [
            cited(text, entry) for text, entry in zip(copy["choices"], (savings, deposit), strict=True)
        ]
        sources = [savings, deposit]
    elif path == "HAND_OFF":
        answer["handoff_channel"] = cited(claims[path], help_desk)
        sources = [help_desk]
    else:
        answer["confidence"] = 0
        answer["notice"] = claims[path]
        sources = []
        followups = []
    return answer, sources, followups


def sample_chunk():
    entry = source("savings", "Fixture savings account")
    passage = CHAT["en"]["claims"][0]
    return {
        **entry, "text": passage, "product": "fixture-savings", "page_type": "product",
        "tier": 1, "lang": "en", "content_hash": hashlib.sha256(passage.encode()).hexdigest(),
        "effective_date": None, "crawled_at": TIME,
    }


def fact_conflict():
    entry = source("fixed-deposit", "Fixture fixed deposit")
    prior = source("fixed-deposit-archive", "Fixture fixed deposit archive")
    return {
        "id": "fixture-conflict-1", "product": "fixture-fd", "attribute": "minimum_deposit",
        "review_owner": "Nisha", "authority_source_id": None,
        "facts": [
            {
                "product": "fixture-fd", "attribute": "minimum_deposit", "value": value,
                "unit": "INR", "effective_date": "2026-12-01", "source_id": item["id"],
                "review_state": "disputed",
            }
            for item, value in ((entry, "1000"), (prior, "2000"))
        ],
    }


def snapshots():
    return [
        {
            "id": identity, "index_name": index_name(model, 1024),
            "embedding": {
                "provider": "fixture", "model": model, "revision": "fixture-v1",
                "dimension": 1024, "preprocessing": "fixture-v1",
            },
            "metric": "cosine", "status": state, "created_at": TIME,
        }
        for identity, model, state in (
            ("fixture-current", "bge-m3", "active"),
            ("fixture-prior", "bge-m3", "ready"),
            ("fixture-incompatible", "fixture-other-model", "ready"),
        )
    ]
