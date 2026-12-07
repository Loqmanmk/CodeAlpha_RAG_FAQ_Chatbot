"""TF-IDF retriever on a tiny fixture dataset with a predictable preprocessor."""

import pytest

from app.retrieval.tfidf import TfidfRetriever, faq_index_text, word_ngrams
from tests.fakes import FakePreprocessor, make_faq

FAQS = [
    make_faq(1, "How do I track my order?", tags=("tracking",)),
    make_faq(2, "How long does delivery take?", tags=("delivery-time",)),
    make_faq(3, "What is your return policy?", tags=("refund",)),
    make_faq(4, "Which payment methods do you accept?", tags=("paypal", "credit-card")),
]


@pytest.fixture
def retriever() -> TfidfRetriever:
    instance = TfidfRetriever(FakePreprocessor(), ngram_max=2)
    instance.rebuild(FAQS)
    return instance


def test_exact_question_ranks_first(retriever: TfidfRetriever) -> None:
    best = retriever.retrieve("How do I track my order?", k=3)[0]
    assert best.faq.id == 1
    assert best.score > 0.8


def test_tags_are_searchable(retriever: TfidfRetriever) -> None:
    assert retriever.retrieve("paypal", k=1)[0].faq.id == 4


def test_hyphenated_tags_are_split(retriever: TfidfRetriever) -> None:
    assert retriever.retrieve("credit card", k=1)[0].faq.id == 4


def test_results_follow_the_retriever_contract(retriever: TfidfRetriever) -> None:
    results = retriever.retrieve("how long to track a delivery order", k=3)
    scores = [r.score for r in results]
    assert 0 < len(results) <= 3
    assert scores == sorted(scores, reverse=True)
    assert all(0.0 < s <= 1.0 for s in scores)
    assert {r.retriever for r in results} == {"tfidf"}


def test_k_limits_results(retriever: TfidfRetriever) -> None:
    assert len(retriever.retrieve("how do you", k=1)) == 1


def test_bigrams_reward_phrase_matches(retriever: TfidfRetriever) -> None:
    # "how long" is a bigram of FAQ 2 only, so it outranks FAQ 1 ("how do").
    assert retriever.retrieve("how long", k=1)[0].faq.id == 2


@pytest.mark.parametrize("query", ["pizza", "zzz qqq", "", "   ", "?!"])
def test_unknown_or_empty_queries_return_nothing(retriever: TfidfRetriever, query: str) -> None:
    assert retriever.retrieve(query, k=3) == []


def test_version_tracks_content(retriever: TfidfRetriever) -> None:
    before = retriever.version
    retriever.rebuild(FAQS)
    assert retriever.version == before  # same data, same fingerprint
    retriever.rebuild([*FAQS[:3], make_faq(4, "Edited question?")])
    assert retriever.version != before


def test_rebuild_replaces_the_index(retriever: TfidfRetriever) -> None:
    retriever.rebuild([make_faq(9, "Do you deliver pizza?")])
    assert retriever.size == 1
    assert retriever.retrieve("pizza", k=3)[0].faq.id == 9
    assert retriever.retrieve("paypal", k=3) == []


def test_empty_index_returns_nothing() -> None:
    retriever = TfidfRetriever(FakePreprocessor(), ngram_max=1)
    assert retriever.size == 0
    assert retriever.retrieve("order", k=3) == []
    retriever.rebuild([])
    assert retriever.retrieve("order", k=3) == []


def test_dataset_without_any_terms_returns_nothing() -> None:
    retriever = TfidfRetriever(FakePreprocessor(), ngram_max=1)
    retriever.rebuild([make_faq(1, "?? !! ...")])
    assert retriever.size == 1
    assert retriever.retrieve("order", k=3) == []


def test_name() -> None:
    assert TfidfRetriever(FakePreprocessor(), ngram_max=1).name == "tfidf"


def test_word_ngrams() -> None:
    assert word_ngrams(["a", "b", "c"], n_max=2) == ["a", "b", "c", "a b", "b c"]
    assert word_ngrams([], n_max=2) == []


def test_index_text_includes_tags_without_hyphens() -> None:
    faq = make_faq(1, "Where is my order?", tags=("order-status", "tracking"))
    assert faq_index_text(faq) == "Where is my order? order status tracking"
