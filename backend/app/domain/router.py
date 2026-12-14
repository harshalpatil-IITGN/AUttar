"""Select a candidate path from evidence before answer generation."""

from dataclasses import dataclass
from typing import Literal

from .retrieval import RetrievalResult


@dataclass(frozen=True)
class EvidenceDecision:
    path: Literal["ANSWER", "CLARIFY", "CANNOT_FIND"]
    products: tuple[str, ...]


def select_evidence(result: RetrievalResult, requested: frozenset[str] = frozenset()) -> EvidenceDecision:
    supported = {hit.passage.product for hit in result.hits}
    if not supported or not requested.issubset(supported):
        return EvidenceDecision("CANNOT_FIND", ())
    products = tuple(sorted(requested or supported))
    if not requested and len(products) > 1:
        return EvidenceDecision("CLARIFY", products)
    return EvidenceDecision("ANSWER", products)
