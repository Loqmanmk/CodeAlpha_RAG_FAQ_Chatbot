"""Build the configured retriever (Factory).

Callers get an ``IndexedRetriever`` and never name a concrete class, so a
new strategy (BM25, embeddings, hybrid) is added here and nowhere else.
"""

from collections.abc import Sequence

from app.core.config import Settings
from app.domain.interfaces import IndexedRetriever, TextPreprocessor
from app.domain.models import Faq
from app.retrieval.tfidf import TfidfRetriever


def build_retriever(
    settings: Settings,
    preprocessor: TextPreprocessor,
    faqs: Sequence[Faq],
) -> IndexedRetriever:
    """Create the retriever and index ``faqs``. Blocking: call off the event loop."""
    retriever = TfidfRetriever(preprocessor, ngram_max=settings.tfidf_ngram_max)
    retriever.rebuild(faqs)
    return retriever
