"""Composable preprocessing steps (Pipeline / Chain of Responsibility).

Each step does one thing and has the same shape as its neighbours, so steps
can be reordered, removed, added or tested in isolation:

    CleanText -> Lowercase -> Tokenize -> RemovePunctuation
              -> RemoveStopwords -> Lemmatize -> NormalizeTokens

The same chain runs on FAQ questions at indexing time and on user messages at
query time. Any difference between the two would silently hurt matching.
"""

import re
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING, ClassVar, Final, Protocol

if TYPE_CHECKING:
    from spacy.language import Language
    from spacy.tokens import Doc

# Words that spaCy lists as stopwords but that carry intent in FAQs:
# negations flip meaning ("not delivered") and question words separate
# "how long does shipping take" from "when does shipping start".
DEFAULT_KEEP_WORDS: Final = frozenset(
    {"no", "not", "never", "without", "how", "what", "when", "where", "why", "which", "who"},
)

SPACY_BATCH_SIZE: Final = 64
# Slice before NFKC (which can expand text) so normalization cost stays bounded.
_PRE_SLICE_FACTOR: Final = 2

_CONTROL_CHARS: Final = re.compile(
    r"[\x00-\x08\x0b-\x1f\x7f-\x9f"
    "\N{ZERO WIDTH SPACE}-\N{RIGHT-TO-LEFT MARK}"
    "\N{WORD JOINER}\N{ZERO WIDTH NO-BREAK SPACE}]",
)
_WHITESPACE: Final = re.compile(r"\s+")
_EDGE_NON_WORD: Final = re.compile(r"^[^\w]+|[^\w]+$")
_APOSTROPHES: Final = str.maketrans(
    dict.fromkeys(
        "\N{RIGHT SINGLE QUOTATION MARK}\N{LEFT SINGLE QUOTATION MARK}"
        "\N{MODIFIER LETTER APOSTROPHE}`",
        "'",
    ),
)


@dataclass(frozen=True, slots=True)
class Token:
    """A token with the linguistic attributes later steps need."""

    text: str
    lemma: str
    is_stop: bool = False
    is_punct: bool = False
    is_space: bool = False


class TextStep(Protocol):
    """A step that rewrites raw text before tokenization."""

    name: ClassVar[str]

    def __call__(self, text: str) -> str:
        """Return the transformed text."""
        ...


class TokenStep(Protocol):
    """A step that filters or rewrites tokens after tokenization."""

    name: ClassVar[str]

    def __call__(self, tokens: list[Token]) -> list[Token]:
        """Return the transformed tokens."""
        ...


# ------------------------------------------------------------------ text steps


class CleanText:
    """Normalize Unicode, drop invisible/control characters and cap the length.

    Users paste text from anywhere: NFKC folds look-alike characters, and the
    cap bounds CPU time per request (a cheap guard against abuse).
    """

    name: ClassVar[str] = "clean"

    def __init__(self, max_chars: int) -> None:
        self._max_chars = max_chars

    def __call__(self, text: str) -> str:
        text = unicodedata.normalize("NFKC", text[: self._max_chars * _PRE_SLICE_FACTOR])
        text = text.translate(_APOSTROPHES)
        text = _CONTROL_CHARS.sub(" ", text)
        return _WHITESPACE.sub(" ", text).strip()[: self._max_chars]


class Lowercase:
    """Case-fold so "Refund" and "refund" are the same term."""

    name: ClassVar[str] = "lowercase"

    def __call__(self, text: str) -> str:
        return text.casefold()


# ------------------------------------------------------------------ tokenizer


class SpacyTokenizer:
    """Split text into tokens with spaCy, keeping lemma and stopword flags."""

    name: ClassVar[str] = "tokenize"

    def __init__(self, nlp: Language, batch_size: int = SPACY_BATCH_SIZE) -> None:
        self._nlp = nlp
        self._batch_size = batch_size

    def __call__(self, text: str) -> list[Token]:
        return _to_tokens(self._nlp(text))

    def many(self, texts: Iterable[str]) -> list[list[Token]]:
        """Tokenize in batches; much faster than one call per text."""
        return [_to_tokens(doc) for doc in self._nlp.pipe(texts, batch_size=self._batch_size)]


def _to_tokens(doc: Doc) -> list[Token]:
    return [
        Token(
            text=tok.text,
            lemma=tok.lemma_.casefold(),
            is_stop=tok.is_stop,
            is_punct=tok.is_punct,
            is_space=tok.is_space,
        )
        for tok in doc
    ]


# ------------------------------------------------------------------ token steps


class RemovePunctuation:
    """Drop punctuation, symbols and whitespace tokens."""

    name: ClassVar[str] = "remove_punctuation"

    def __call__(self, tokens: list[Token]) -> list[Token]:
        return [
            t
            for t in tokens
            if not (t.is_punct or t.is_space) and any(ch.isalnum() for ch in t.text)
        ]


class RemoveStopwords:
    """Drop very common words that carry no meaning, except a keep-list."""

    name: ClassVar[str] = "remove_stopwords"

    def __init__(self, keep: frozenset[str] = DEFAULT_KEEP_WORDS) -> None:
        self._keep = keep

    def __call__(self, tokens: list[Token]) -> list[Token]:
        return [t for t in tokens if not t.is_stop or t.text in self._keep or t.lemma in self._keep]


class Lemmatize:
    """Replace each word by its dictionary form ("returned" -> "return")."""

    name: ClassVar[str] = "lemmatize"

    def __call__(self, tokens: list[Token]) -> list[Token]:
        return [replace(t, text=t.lemma) if t.lemma.strip() else t for t in tokens]


class NormalizeTokens:
    """Trim leftover edge symbols (e.g. "'s") and drop empty tokens."""

    name: ClassVar[str] = "normalize"

    def __call__(self, tokens: list[Token]) -> list[Token]:
        cleaned = (replace(t, text=_EDGE_NON_WORD.sub("", t.text)) for t in tokens)
        return [t for t in cleaned if t.text]
