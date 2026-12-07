"""Hybrid score fusion (Composite over fake child retrievers)."""

import pytest

from app.retrieval.hybrid import HybridRetriever, WeightedRetriever
from tests.fakes import FakeRetriever, make_faq, retrieved

A = make_faq(1, "Question A?")
B = make_faq(2, "Question B?")
C = make_faq(3, "Question C?")


def hybrid(
    semantic: FakeRetriever, lexical: FakeRetriever, alpha: float, candidate_k: int = 10
) -> HybridRetriever:
    return HybridRetriever(
        [WeightedRetriever(semantic, alpha), WeightedRetriever(lexical, 1 - alpha)],
        candidate_k=candidate_k,
    )


def test_weighted_sum_of_child_scores() -> None:
    semantic = FakeRetriever([retrieved(A, 0.8), retrieved(B, 0.6)])
    lexical = FakeRetriever([retrieved(B, 1.0), retrieved(A, 0.2)])
    results = hybrid(semantic, lexical, alpha=0.7).retrieve("q", k=2)

    scores = {r.faq.id: r.score for r in results}
    assert scores[1] == pytest.approx(0.7 * 0.8 + 0.3 * 0.2)  # 0.62
    assert scores[2] == pytest.approx(0.7 * 0.6 + 0.3 * 1.0)  # 0.72
    assert [r.faq.id for r in results] == [2, 1]
    assert {r.retriever for r in results} == {"hybrid"}


def test_missing_from_one_child_counts_as_zero() -> None:
    semantic = FakeRetriever([retrieved(C, 0.9)])
    lexical = FakeRetriever([retrieved(A, 0.9)])
    results = hybrid(semantic, lexical, alpha=0.5).retrieve("q", k=3)
    assert {r.faq.id: r.score for r in results} == {1: 0.45, 3: 0.45}
    assert [r.faq.id for r in results] == [1, 3]  # tie broken by lower id


@pytest.mark.parametrize(("alpha", "winner"), [(1.0, 1), (0.0, 2)])
def test_alpha_extremes_reduce_to_one_child(alpha: float, winner: int) -> None:
    semantic = FakeRetriever([retrieved(A, 0.9)])
    lexical = FakeRetriever([retrieved(B, 0.9)])
    retriever = hybrid(semantic, lexical, alpha=alpha)
    results = retriever.retrieve("q", k=3)
    assert [r.faq.id for r in results] == [winner]


def test_zero_weight_child_is_not_queried() -> None:
    semantic = FakeRetriever([retrieved(A, 0.9)])
    lexical = FakeRetriever([retrieved(B, 0.9)])
    hybrid(semantic, lexical, alpha=1.0).retrieve("q", k=1)
    assert lexical.calls == []


def test_children_get_the_candidate_pool() -> None:
    semantic, lexical = FakeRetriever(), FakeRetriever()
    hybrid(semantic, lexical, alpha=0.5, candidate_k=20).retrieve("q", k=3)
    assert semantic.calls == [("q", 20)]
    assert lexical.calls == [("q", 20)]


def test_k_larger_than_pool_is_respected() -> None:
    semantic, lexical = FakeRetriever(), FakeRetriever()
    hybrid(semantic, lexical, alpha=0.5, candidate_k=2).retrieve("q", k=5)
    assert semantic.calls == [("q", 5)]


def test_k_limits_output() -> None:
    semantic = FakeRetriever([retrieved(A, 0.9), retrieved(B, 0.8), retrieved(C, 0.7)])
    lexical = FakeRetriever()
    assert len(hybrid(semantic, lexical, alpha=0.5).retrieve("q", k=2)) == 2


def test_no_results_from_children() -> None:
    assert hybrid(FakeRetriever(), FakeRetriever(), alpha=0.5).retrieve("q", k=3) == []


def test_rebuild_reaches_every_child_and_shares_version() -> None:
    semantic, lexical = FakeRetriever([retrieved(A, 0.1)]), FakeRetriever()
    retriever = hybrid(semantic, lexical, alpha=0.5)
    retriever.rebuild([A, B])
    assert semantic.rebuilt_with == [[A, B]]
    assert lexical.rebuilt_with == [[A, B]]
    assert retriever.version == semantic.version
    assert retriever.size == semantic.size
    assert retriever.name == "hybrid"


@pytest.mark.parametrize(
    ("weights", "message"),
    [
        ([], "at least one"),
        ([0.5, 0.6], "add up to 1"),
        ([1.2, -0.2], "non-negative"),
    ],
)
def test_invalid_configuration_is_rejected(weights: list[float], message: str) -> None:
    components = [WeightedRetriever(FakeRetriever(), w) for w in weights]
    with pytest.raises(ValueError, match=message):
        HybridRetriever(components, candidate_k=10)
