"""Build the configured retriever (Factory).

Callers get an ``IndexedRetriever`` and never name a concrete class, so a
new strategy (e.g. BM25) is added here and nowhere else.
"""

from collections.abc import Sequence
from typing import assert_never

from app.core.config import Settings
from app.domain.interfaces import IndexedRetriever, TextPreprocessor
from app.domain.models import Faq
from app.retrieval.embedding import DOCUMENT_BUILDERS, EmbeddingRetriever
from app.retrieval.encoder import SentenceTransformerEncoder, load_sentence_model
from app.retrieval.hybrid import HybridRetriever, WeightedRetriever
from app.retrieval.tfidf import TfidfRetriever


def build_tfidf(settings: Settings, preprocessor: TextPreprocessor) -> TfidfRetriever:
    """Lexical retriever (not yet indexed)."""
    return TfidfRetriever(preprocessor, ngram_max=settings.tfidf_ngram_max)


def build_embedding(settings: Settings) -> EmbeddingRetriever:
    """Semantic retriever (not yet indexed). Loads the embedding model."""
    encoder = SentenceTransformerEncoder(load_sentence_model(settings.embedding_model))
    return EmbeddingRetriever(
        encoder,
        max_query_chars=settings.nlp_max_input_chars,
        document=DOCUMENT_BUILDERS[settings.embedding_document],
    )


def build_retriever(
    settings: Settings,
    preprocessor: TextPreprocessor,
    faqs: Sequence[Faq],
) -> IndexedRetriever:
    """Create the configured retriever and index ``faqs``. Blocking: run off the event loop."""
    retriever: IndexedRetriever
    match settings.retriever:
        case "tfidf":
            retriever = build_tfidf(settings, preprocessor)
        case "embedding":
            retriever = build_embedding(settings)
        case "hybrid":
            alpha = settings.hybrid_alpha
            retriever = HybridRetriever(
                [
                    WeightedRetriever(build_embedding(settings), weight=alpha),
                    WeightedRetriever(build_tfidf(settings, preprocessor), weight=1 - alpha),
                ],
                candidate_k=settings.hybrid_candidate_k,
            )
        case _:  # pragma: no cover - Settings only allows the three kinds above
            assert_never(settings.retriever)
    retriever.rebuild(faqs)
    return retriever
