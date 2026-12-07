import numpy as np
import pytest

from app.domain.models import RetrievedFaq
from app.retrieval.ranking import top_k
from tests.fakes import make_faq

FAQS = [make_faq(i, f"Question number {i}?") for i in (1, 2, 3, 4)]


def ids(results: list[RetrievedFaq]) -> list[int]:
    return [r.faq.id for r in results]


def test_sorted_best_first_and_limited_to_k() -> None:
    results = top_k(np.array([0.2, 0.9, 0.5, 0.7]), FAQS, k=3, retriever="x")
    assert ids(results) == [2, 4, 3]
    assert [r.score for r in results] == [0.9, 0.7, 0.5]


def test_ties_broken_by_lower_id() -> None:
    results = top_k(np.array([0.5, 0.5, 0.5, 0.1]), FAQS, k=3, retriever="x")
    assert ids(results) == [1, 2, 3]


def test_zero_and_negative_scores_are_dropped() -> None:
    results = top_k(np.array([0.0, -0.3, 0.4, 0.0]), FAQS, k=4, retriever="x")
    assert ids(results) == [3]


def test_scores_are_clipped_to_one() -> None:
    (best,) = top_k(np.array([1.0000002, 0.0, 0.0, 0.0]), FAQS, k=1, retriever="x")
    assert best.score == 1.0


def test_retriever_name_is_recorded() -> None:
    (best,) = top_k(np.array([0.3, 0.0, 0.0, 0.0]), FAQS, k=1, retriever="tfidf")
    assert best.retriever == "tfidf"


@pytest.mark.parametrize("k", [0, -1])
def test_non_positive_k_returns_nothing(k: int) -> None:
    assert top_k(np.array([0.9, 0.9, 0.9, 0.9]), FAQS, k=k, retriever="x") == []


def test_empty_dataset_returns_nothing() -> None:
    assert top_k(np.array([]), [], k=3, retriever="x") == []
