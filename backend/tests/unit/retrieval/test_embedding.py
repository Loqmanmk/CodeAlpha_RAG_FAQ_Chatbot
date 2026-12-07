"""Embedding retriever with a deterministic fake encoder (no model download)."""

import numpy as np
import pytest

from app.retrieval.embedding import (
    EmbeddingRetriever,
    question_and_answer,
    question_and_tags,
    question_only,
)
from app.retrieval.faiss_index import FaissVectorIndex
from tests.fakes import FakeEncoder, make_faq

FAQS = [
    make_faq(1, "Where is my package?"),
    make_faq(2, "How do I get a refund?"),
    make_faq(3, "Which payment methods do you accept?"),
]
VOCABULARY = ["package", "where", "refund", "payment", "methods", "accept"]


@pytest.fixture
def encoder() -> FakeEncoder:
    # "parcel" means "package" and "money" means "refund": meaning without shared words.
    return FakeEncoder(VOCABULARY, synonyms={"parcel": "package", "money": "refund"})


@pytest.fixture
def retriever(encoder: FakeEncoder) -> EmbeddingRetriever:
    instance = EmbeddingRetriever(encoder, max_query_chars=100)
    instance.rebuild(FAQS)
    return instance


def test_matches_meaning_without_shared_words(retriever: EmbeddingRetriever) -> None:
    assert retriever.retrieve("parcel???", k=1)[0].faq.id == 1
    assert retriever.retrieve("I want my money back", k=1)[0].faq.id == 2


def test_results_follow_the_retriever_contract(retriever: EmbeddingRetriever) -> None:
    results = retriever.retrieve("where is the refund package", k=3)
    scores = [r.score for r in results]
    assert scores == sorted(scores, reverse=True)
    assert all(0.0 < s <= 1.0 for s in scores)
    assert {r.retriever for r in results} == {"embedding"}


def test_identical_question_scores_one(retriever: EmbeddingRetriever) -> None:
    assert retriever.retrieve("Which payment methods do you accept?", k=1)[0].score == 1.0


@pytest.mark.parametrize("query", ["", "   ", "nothing known here"])
def test_empty_or_unknown_query_returns_nothing(retriever: EmbeddingRetriever, query: str) -> None:
    assert retriever.retrieve(query, k=3) == []


def test_query_is_truncated(encoder: FakeEncoder) -> None:
    retriever = EmbeddingRetriever(encoder, max_query_chars=8)
    retriever.rebuild(FAQS)
    # Only "refund p" survives the cap, so "payment" (later in the text) is ignored.
    assert retriever.retrieve("refund payment methods accept", k=1)[0].faq.id == 2


def test_rebuild_swaps_index_and_version(retriever: EmbeddingRetriever) -> None:
    before = retriever.version
    retriever.rebuild(FAQS[:1])
    assert retriever.size == 1
    assert retriever.version != before
    assert retriever.retrieve("refund", k=3) == []


def test_empty_retriever(encoder: FakeEncoder) -> None:
    retriever = EmbeddingRetriever(encoder, max_query_chars=100)
    assert retriever.size == 0
    assert retriever.name == "embedding"
    assert retriever.retrieve("package", k=3) == []


def test_index_is_embedded_once_per_rebuild(encoder: FakeEncoder) -> None:
    retriever = EmbeddingRetriever(encoder, max_query_chars=100)
    retriever.rebuild(FAQS)
    retriever.retrieve("package", k=1)
    retriever.retrieve("refund", k=1)
    assert encoder.calls == 3  # one batch for the FAQs + one per query


# ------------------------------------------------------------------ FAQ documents


def test_document_builders() -> None:
    faq = make_faq(
        1, "Which payment methods do you accept?", answer="Cards.", tags=("paypal", "credit-card")
    )
    assert question_only(faq) == "Which payment methods do you accept?"
    assert question_and_tags(faq) == "Which payment methods do you accept? (paypal, credit card)"
    assert question_and_answer(faq) == "Which payment methods do you accept? Cards."
    assert question_and_tags(make_faq(2, "No tags here?")) == "No tags here?"


def test_tags_make_keywords_findable(encoder: FakeEncoder) -> None:
    faqs = [make_faq(1, "How do I pay?", tags=("payment",)), make_faq(2, "Where is my package?")]
    with_tags = EmbeddingRetriever(encoder, max_query_chars=100, document=question_and_tags)
    with_tags.rebuild(faqs)
    assert with_tags.retrieve("payment", k=1)[0].faq.id == 1


# ------------------------------------------------------------------ FAISS index


def test_faiss_scores_in_dataset_order() -> None:
    vectors = np.eye(3, dtype=np.float32)
    index = FaissVectorIndex(vectors)
    scores = index.scores(np.array([0.0, 1.0, 0.0], dtype=np.float32))
    assert index.size == 3
    assert scores.tolist() == [0.0, 1.0, 0.0]


def test_faiss_empty_index() -> None:
    index = FaissVectorIndex(np.zeros((0, 4), dtype=np.float32))
    assert index.size == 0
    assert index.scores(np.ones(4, dtype=np.float32)).size == 0
