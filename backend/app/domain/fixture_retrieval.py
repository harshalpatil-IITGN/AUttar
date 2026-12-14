"""Run the Gate 2 Core fixture smoke with no model or cloud calls."""

import json
from types import MappingProxyType

from backend.app.index_contract import chunk_prefix, index_name

from .retrieval import HybridIndex, Passage
from .router import select_evidence

TOPICS = (
    ("savings", "statement", "bachat", "बचत"),
    ("deposit", "tenure", "jama", "जमा"),
)
FINGERPRINT = MappingProxyType({
    "provider": "fixture", "model": "fixture-topics", "revision": "1",
    "dimension": len(TOPICS), "preprocessing": "fixture-topic-aliases-v1",
})
SNAPSHOT = {
    "id": "gate2-fixture-v1", "index_name": index_name("fixture-topics", len(TOPICS)),
    "embedding": dict(FINGERPRINT), "metric": "cosine", "status": "active",
    "created_at": "2026-12-13T00:00:00Z",
}
PASSAGES = (
    Passage(chunk_prefix("https://au-example.invalid/savings") + "1",
            "Fixture savings account provides a monthly statement.", "savings", 1),
    Passage(chunk_prefix("https://au-example.invalid/deposit") + "1",
            "Fixture fixed deposit allows a choice of tenure.", "fixed-deposit", 1),
    Passage(chunk_prefix("https://au-example.invalid/savings-faq") + "1",
            "Fixture savings account provides a monthly statement.", "savings", 2),
)
CASES = (
    ("en-savings", "monthly savings statement", frozenset({"savings"})),
    ("hi-deposit", "सावधि जमा की अवधि", frozenset({"fixed-deposit"})),
    ("hinglish-comparison", "bachat aur jama compare", frozenset({"savings", "fixed-deposit"})),
    ("en-ambiguous", "savings or deposit", frozenset()),
    ("en-unsupported", "weather forecast", frozenset()),
)


class FixtureEmbedder:
    @property
    def fingerprint(self) -> dict:
        return dict(FINGERPRINT)

    def embed(self, masked_text: str) -> tuple[float, ...]:
        return tuple(float(any(alias in masked_text.casefold() for alias in topic)) for topic in TOPICS)


def build_fixture_index() -> HybridIndex:
    return HybridIndex(SNAPSHOT, PASSAGES, FixtureEmbedder(), min_dense_similarity=0.5)


def main() -> None:
    index = build_fixture_index()
    for case, text, products in CASES:
        result = index.search(text, products=products, limit=2)
        decision = select_evidence(result, products)
        print(json.dumps({
            "fixture": True, "case": case, "snapshot_id": result.snapshot_id,
            "ranked_ids": result.ranked_ids, "path": decision.path,
        }))


if __name__ == "__main__":
    main()
