"""The factory picks and indexes the configured strategy."""

import pytest

from app.core.config import Settings
from app.retrieval import factory
from app.retrieval.embedding import EmbeddingRetriever
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.tfidf import TfidfRetriever
from tests.fakes import FakeEncoder, FakePreprocessor, make_faq

FAQS = [make_faq(1, "Where is my package?"), make_faq(2, "How do I get a refund?")]


@pytest.fixture(autouse=True)
def no_model_download(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_embedding(settings: Settings) -> EmbeddingRetriever:
        return EmbeddingRetriever(FakeEncoder(["package", "refund"]), max_query_chars=100)

    monkeypatch.setattr(factory, "build_embedding", fake_embedding)


@pytest.mark.parametrize(
    ("kind", "expected"),
    [("tfidf", TfidfRetriever), ("embedding", EmbeddingRetriever), ("hybrid", HybridRetriever)],
)
def test_builds_and_indexes_the_configured_retriever(kind: str, expected: type) -> None:
    settings = Settings(_env_file=None, retriever=kind)  # type: ignore[arg-type]
    retriever = factory.build_retriever(settings, FakePreprocessor(), FAQS)
    assert isinstance(retriever, expected)
    assert retriever.size == 2
    assert retriever.retrieve("refund", k=1)[0].faq.id == 2


def test_unknown_retriever_is_rejected_by_settings() -> None:
    with pytest.raises(ValueError, match="retriever"):
        Settings(_env_file=None, retriever="bm25")  # type: ignore[arg-type]
