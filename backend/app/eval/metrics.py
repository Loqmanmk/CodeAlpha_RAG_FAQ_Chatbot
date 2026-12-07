"""Ranking metrics as pure functions.

A *rank* is the 1-based position of the correct FAQ in a result list, or
``None`` when it was not returned at all.
"""

from collections.abc import Sequence

from app.domain.models import RetrievedFaq

Rank = int | None


def rank_of(expected_id: int, results: Sequence[RetrievedFaq]) -> Rank:
    """1-based position of ``expected_id`` in ``results``, or None if absent."""
    for position, item in enumerate(results, start=1):
        if item.faq.id == expected_id:
            return position
    return None


def top_k_accuracy(ranks: Sequence[Rank], k: int) -> float:
    """Share of questions whose correct FAQ is among the first ``k`` results."""
    if not ranks:
        return 0.0
    return sum(1 for r in ranks if r is not None and r <= k) / len(ranks)


def mean_reciprocal_rank(ranks: Sequence[Rank]) -> float:
    """Average of 1/rank (0 when missing): rewards putting the answer near the top."""
    if not ranks:
        return 0.0
    return sum(1 / r for r in ranks if r is not None) / len(ranks)
