import pytest

from backend.app.domain.fixture_retrieval import (
    CASES, PASSAGES, SNAPSHOT, FixtureEmbedder, build_fixture_index,
)
from backend.app.domain.retrieval import HybridIndex
from backend.app.domain.router import select_evidence


@pytest.mark.parametrize(
    ("case", "expected_ranks", "expected_path"),
    [(0, (0, 2), "ANSWER"), (1, (1,), "ANSWER"), (2, (0, 1), "ANSWER"),
     (3, (0, 1), "CLARIFY"), (4, (), "CANNOT_FIND")],
)
def test_fixture_retrieval(case, expected_ranks, expected_path):
    index = build_fixture_index()
    _, query, products = CASES[case]
    result = index.search(query, products=products, limit=2)
    assert result.snapshot_id == "gate2-fixture-v1"
    expected = tuple(PASSAGES[i].chunk_id for i in expected_ranks)
    if case in (2, 3):
        assert set(result.ranked_ids) == set(expected)
    else:
        assert result.ranked_ids == expected
    assert select_evidence(result, products).path == expected_path


def test_filter_and_missing_evidence_fail_closed():
    index = build_fixture_index()
    result = index.search("savings monthly", products=frozenset({"fixed-deposit"}))
    assert result.ranked_ids == ()
    result = index.search("savings monthly")
    assert select_evidence(result, frozenset({"savings", "fixed-deposit"})).path == "CANNOT_FIND"


def test_same_dimension_different_model_rejected_before_encoding():
    class WrongEmbedder(FixtureEmbedder):
        @property
        def fingerprint(self):
            return {**super().fingerprint, "model": "other-model"}

        def embed(self, masked_text):
            pytest.fail("An incompatible embedder received input")

    with pytest.raises(ValueError, match="incompatible"):
        HybridIndex(SNAPSHOT, PASSAGES, WrongEmbedder(), min_dense_similarity=0.5)


def test_sparse_and_dense_signals_can_each_retrieve():
    index = build_fixture_index()
    assert index.search("monthly").ranked_ids[0] == PASSAGES[0].chunk_id
    assert index.search("जमा").ranked_ids == (PASSAGES[1].chunk_id,)
