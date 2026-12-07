"""Build the preprocessing pipeline from settings (Factory)."""

from functools import lru_cache

import spacy
from spacy.language import Language

from app.core.config import Settings
from app.nlp.pipeline import PreprocessingPipeline
from app.nlp.steps import (
    CleanText,
    Lemmatize,
    Lowercase,
    NormalizeTokens,
    RemovePunctuation,
    RemoveStopwords,
    SpacyTokenizer,
)

# Only tokenization, POS tags (needed by the lemmatizer) and lemmas are used;
# skipping the parser and NER makes loading and inference much faster.
_UNUSED_SPACY_COMPONENTS = ("parser", "ner")


@lru_cache(maxsize=2)
def load_spacy_model(name: str) -> Language:
    """Load a spaCy model once per process; it is large and read-only."""
    return spacy.load(name, disable=list(_UNUSED_SPACY_COMPONENTS))


def build_preprocessor(settings: Settings) -> PreprocessingPipeline:
    """Assemble the default chain. Blocking (loads a model): call off the event loop."""
    return PreprocessingPipeline(
        text_steps=[CleanText(max_chars=settings.nlp_max_input_chars), Lowercase()],
        tokenizer=SpacyTokenizer(load_spacy_model(settings.spacy_model)),
        token_steps=[RemovePunctuation(), RemoveStopwords(), Lemmatize(), NormalizeTokens()],
    )
