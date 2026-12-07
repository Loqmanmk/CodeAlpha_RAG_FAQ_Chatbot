import pytest

from app.eval.metrics import mean_reciprocal_rank, rank_of, top_k_accuracy
from tests.fakes import make_faq, retrieved

RESULTS = [retrieved(make_faq(i, f"Question {i}?"), 1 - i / 10) for i in (5, 2, 9)]


@pytest.mark.parametrize(("faq_id", "rank"), [(5, 1), (2, 2), (9, 3), (7, None)])
def test_rank_of(faq_id: int, rank: int | None) -> None:
    assert rank_of(faq_id, RESULTS) == rank


def test_rank_of_empty_results() -> None:
    assert rank_of(1, []) is None


def test_top_k_accuracy() -> None:
    ranks = [1, 2, 3, None]
    assert top_k_accuracy(ranks, 1) == 0.25
    assert top_k_accuracy(ranks, 3) == 0.75


def test_mean_reciprocal_rank() -> None:
    # (1/1 + 1/2 + 1/4 + 0) / 4
    assert mean_reciprocal_rank([1, 2, 4, None]) == pytest.approx(0.4375)


def test_perfect_and_empty() -> None:
    assert mean_reciprocal_rank([1, 1]) == 1.0
    assert top_k_accuracy([], 1) == 0.0
    assert mean_reciprocal_rank([]) == 0.0
