"""Hybrid retrieval: a weighted blend of other retrievers (Strategy + Composite).

final score = sum(weight_i * score_i), e.g. alpha * semantic + (1 - alpha) * lexical
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.domain.interfaces import IndexedRetriever
from app.domain.models import Faq, RetrievedFaq

WEIGHT_TOLERANCE = 1e-6
SCORE_DECIMALS = 4


@dataclass(frozen=True, slots=True)
class WeightedRetriever:
    """A child retriever and its share of the final score."""

    retriever: IndexedRetriever
    weight: float


class HybridRetriever:
    """Composite: looks like one retriever, delegates to several.

    Lexical search is precise on exact wording; semantic search survives
    paraphrases. Blending both is more robust than either alone, and the
    Composite means ``ChatService`` cannot tell the difference. Adding a third
    child (e.g. BM25) is a configuration change, not a code change here.
    """

    def __init__(self, components: Sequence[WeightedRetriever], candidate_k: int) -> None:
        if not components:
            msg = "A hybrid retriever needs at least one component."
            raise ValueError(msg)
        if any(c.weight < 0 for c in components):
            msg = "Hybrid weights must be non-negative."
            raise ValueError(msg)
        if abs(sum(c.weight for c in components) - 1.0) > WEIGHT_TOLERANCE:
            msg = "Hybrid weights must add up to 1 so scores stay in [0, 1]."
            raise ValueError(msg)
        self._components = tuple(components)
        self._candidate_k = candidate_k

    @property
    def name(self) -> str:
        """Identifier used in responses and logs."""
        return "hybrid"

    @property
    def size(self) -> int:
        """Number of FAQs indexed (all children index the same set)."""
        return self._components[0].retriever.size

    @property
    def version(self) -> str:
        """Fingerprint of the indexed FAQs (shared by every child)."""
        return self._components[0].retriever.version

    def rebuild(self, faqs: Sequence[Faq]) -> None:
        """Rebuild every child index from the same FAQs."""
        for component in self._components:
            component.retriever.rebuild(faqs)

    def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
        """Fuse each child's candidates by weighted sum of their scores.

        Each child returns its best ``candidate_k`` FAQs; a FAQ missing from a
        child's list counts as 0 for that child. With a pool larger than ``k``
        the approximation is negligible and keeps fusion cost bounded.
        """
        pool = max(k, self._candidate_k)
        fused: dict[int, float] = {}
        faqs: dict[int, Faq] = {}
        for component in self._components:
            if component.weight == 0:
                continue
            for item in component.retriever.retrieve(query, pool):
                faqs[item.faq.id] = item.faq
                fused[item.faq.id] = fused.get(item.faq.id, 0.0) + component.weight * item.score

        ranked = sorted(fused.items(), key=lambda pair: (-pair[1], pair[0]))[:k]
        return [
            RetrievedFaq(
                faq=faqs[faq_id],
                score=min(1.0, round(score, SCORE_DECIMALS)),
                retriever=self.name,
            )
            for faq_id, score in ranked
            if score > 0
        ]
