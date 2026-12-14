"""Rank passages in one embedding snapshot using BM25 and cosine similarity."""

from collections import Counter
from dataclasses import dataclass
from math import fsum, isfinite, log1p, sqrt
from re import findall
from typing import Protocol, Sequence
from unicodedata import normalize

from backend.app.index_contract import compatible_snapshot


class Embedder(Protocol):
    @property
    def fingerprint(self) -> dict: ...

    def embed(self, masked_text: str) -> Sequence[float]: ...


@dataclass(frozen=True)
class Passage:
    chunk_id: str
    text: str
    product: str
    tier: int


@dataclass(frozen=True)
class RankedPassage:
    passage: Passage
    score: float


@dataclass(frozen=True)
class RetrievalResult:
    snapshot_id: str
    hits: tuple[RankedPassage, ...]

    @property
    def ranked_ids(self) -> tuple[str, ...]:
        return tuple(hit.passage.chunk_id for hit in self.hits)


def tokens(text: str) -> list[str]:
    # Preserve combining marks in Devanagari as well as Latin letters and digits.
    normalized = normalize("NFKC", text).casefold()
    return findall(r"[^\W_]+(?:[\u0900-\u0903\u093a-\u094f\u0951-\u0957\u0962\u0963]+[^\W_]*)*", normalized)


def unit_vector(values: Sequence[float], dimension: int) -> tuple[float, ...]:
    if len(values) != dimension or not all(isfinite(value) for value in values):
        raise ValueError("Invalid embedding vector for the pinned snapshot")
    length = sqrt(fsum(value * value for value in values))
    return tuple(value / length for value in values) if length else tuple(values)


class HybridIndex:
    def __init__(
        self,
        snapshot: dict,
        passages: Sequence[Passage],
        embedder: Embedder,
        *,
        min_dense_similarity: float,
        vectors: Sequence[Sequence[float]] | None = None,
    ):
        self.snapshot_id = snapshot["id"]
        self.embedder = embedder
        self.dimension = snapshot["embedding"]["dimension"]
        self.min_dense_similarity = min_dense_similarity
        self.passages = {passage.chunk_id: passage for passage in passages}
        if len(self.passages) != len(passages):
            raise ValueError("Duplicate chunk IDs in snapshot")
        if snapshot["metric"] != "cosine" or not compatible_snapshot(
            {**snapshot, "embedding": embedder.fingerprint}, snapshot
        ):
            raise ValueError("Embedder is incompatible with the pinned snapshot")

        self.terms = {item.chunk_id: Counter(tokens(item.text)) for item in passages}
        self.lengths = {key: sum(counts.values()) for key, counts in self.terms.items()}
        self.average_length = (sum(self.lengths.values()) / len(passages) if passages else 0) or 1
        self.document_frequencies = Counter(word for counts in self.terms.values() for word in counts)
        if vectors is None:
            vectors = [embedder.embed(item.text) for item in passages]
        self.vectors = {item.chunk_id: unit_vector(vector, self.dimension)
                        for item, vector in zip(passages, vectors, strict=True)}
        self.embedding = dict(snapshot["embedding"])

    def search(
        self, masked_query: str, *, products: frozenset[str] = frozenset(), limit: int = 5
    ) -> RetrievalResult:
        if limit < 1:
            raise ValueError("Retrieval limit must be positive")
        if self.embedder.fingerprint != self.embedding:
            raise ValueError("Embedder changed after the snapshot was pinned")
        words = set(tokens(masked_query))
        if not words:
            return RetrievalResult(self.snapshot_id, ())

        query_vector = unit_vector(self.embedder.embed(masked_query), self.dimension)
        sparse, dense = {}, {}
        for key, item in self.passages.items():
            if products and item.product not in products:
                continue
            bm25 = self._bm25(key, words)
            similarity = fsum(a * b for a, b in zip(query_vector, self.vectors[key], strict=True))
            if bm25 > 0:
                sparse[key] = bm25
            if similarity >= self.min_dense_similarity and similarity > 0:
                dense[key] = similarity

        # Reciprocal rank fusion avoids comparing raw BM25 scores to cosine scores.
        fused: Counter[str] = Counter()
        for scores in (sparse, dense):
            ranked = sorted(scores, key=lambda key: (-scores[key], self.passages[key].tier, key))
            for rank, key in enumerate(ranked, start=1):
                fused[key] += 1 / (60 + rank)
        ordered = sorted(fused, key=lambda key: (-fused[key], self.passages[key].tier, key))
        hits = tuple(RankedPassage(self.passages[key], fused[key]) for key in ordered[:limit])
        return RetrievalResult(self.snapshot_id, hits)

    def _bm25(self, key: str, words: set[str]) -> float:
        counts = self.terms[key]
        length_factor = 1.2 * (0.25 + 0.75 * self.lengths[key] / self.average_length)
        return fsum(
            log1p((len(self.passages) - self.document_frequencies[word] + 0.5)
                  / (self.document_frequencies[word] + 0.5))
            * counts[word] * 2.2 / (counts[word] + length_factor)
            for word in sorted(words & counts.keys())
        )
