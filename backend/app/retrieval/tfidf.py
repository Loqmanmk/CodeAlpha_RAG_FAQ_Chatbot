"""Lexical retrieval: TF-IDF vectors compared with cosine similarity."""

from collections.abc import Sequence
from dataclasses import dataclass
from functools import partial
from typing import Any

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from app.domain.interfaces import TextPreprocessor
from app.domain.models import Faq, RetrievedFaq, faq_fingerprint
from app.retrieval.ranking import top_k


def faq_index_text(faq: Faq) -> str:
    """Text indexed for one FAQ: its question plus its curated tags.

    The answer is left out on purpose: it is long and full of words that are
    not what users ask about, which would dilute the question terms.
    """
    tags = " ".join(tag.replace("-", " ") for tag in faq.tags)
    return f"{faq.question} {tags}".strip()


def word_ngrams(tokens: list[str], n_max: int) -> list[str]:
    """Unigrams up to ``n_max``-grams, so phrases like "how long" become features."""
    return [
        " ".join(tokens[start : start + n])
        for n in range(1, n_max + 1)
        for start in range(len(tokens) - n + 1)
    ]


@dataclass(frozen=True, slots=True)
class _Index:
    """Immutable snapshot, replaced as a whole so readers never see half an index."""

    faqs: tuple[Faq, ...] = ()
    vectorizer: TfidfVectorizer | None = None
    matrix: Any = None  # scipy sparse matrix (untyped library)
    version: str = faq_fingerprint(())


class TfidfRetriever:
    """Strategy: lexical matching on preprocessed (spaCy) terms.

    Strong when users reuse the FAQ's words; weak on paraphrases, which is
    what the embedding retriever complements later.
    """

    def __init__(self, preprocessor: TextPreprocessor, ngram_max: int) -> None:
        self._preprocessor = preprocessor
        self._ngram_max = ngram_max
        self._index = _Index()

    @property
    def name(self) -> str:
        """Identifier used in responses and logs."""
        return "tfidf"

    @property
    def size(self) -> int:
        """Number of FAQs in the current index."""
        return len(self._index.faqs)

    @property
    def version(self) -> str:
        """Fingerprint of the indexed FAQs."""
        return self._index.version

    def rebuild(self, faqs: Sequence[Faq]) -> None:
        """Re-fit the vocabulary and vectors; swaps the index atomically."""
        version = faq_fingerprint(faqs)
        documents = self._preprocessor.tokens_many(faq_index_text(faq) for faq in faqs)
        if not any(documents):
            self._index = _Index(faqs=tuple(faqs), version=version)
            return
        vectorizer = TfidfVectorizer(
            analyzer=partial(word_ngrams, n_max=self._ngram_max),
            sublinear_tf=True,  # a repeated word should not dominate a short question
            norm="l2",
        )
        matrix = vectorizer.fit_transform(documents)
        self._index = _Index(
            faqs=tuple(faqs), vectorizer=vectorizer, matrix=matrix, version=version
        )

    def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
        """Cosine similarity between the query vector and every FAQ vector."""
        index = self._index  # one consistent snapshot for the whole call
        if index.vectorizer is None:
            return []
        terms = self._preprocessor.tokens(query)
        if not terms:
            return []
        query_vector = index.vectorizer.transform([terms])
        if query_vector.nnz == 0:  # no known term: nothing can match
            return []
        scores = cosine_similarity(query_vector, index.matrix).ravel()
        return top_k(scores, index.faqs, k, self.name)
