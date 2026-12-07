"""Turn a vector of similarity scores into the shared ``RetrievedFaq`` contract.

Kept in one place so every retriever ranks, clips and breaks ties the same
way, which is what makes them interchangeable (Liskov).
"""

from collections.abc import Sequence

import numpy as np
from numpy.typing import NDArray

from app.domain.models import Faq, RetrievedFaq

SCORE_DECIMALS = 4


def top_k(
    scores: NDArray[np.floating],
    faqs: Sequence[Faq],
    k: int,
    retriever: str,
) -> list[RetrievedFaq]:
    """Best ``k`` FAQs with a positive score; ties go to the lower FAQ id (stable output)."""
    if k <= 0 or len(faqs) == 0:
        return []
    clipped = np.clip(np.asarray(scores, dtype=np.float64), 0.0, 1.0)
    ids = np.fromiter((faq.id for faq in faqs), dtype=np.int64, count=len(faqs))
    # lexsort sorts by the last key first: score descending, then id ascending.
    order = np.lexsort((ids, -clipped))
    results: list[RetrievedFaq] = []
    for position in order[:k]:
        score = round(float(clipped[position]), SCORE_DECIMALS)
        if score <= 0.0:
            break
        results.append(RetrievedFaq(faq=faqs[position], score=score, retriever=retriever))
    return results
