"""Each preprocessing step, tested on its own.

Special characters are built with chr() so this file stays plain ASCII.
"""

import pytest

from app.nlp.steps import (
    CleanText,
    Lemmatize,
    Lowercase,
    NormalizeTokens,
    RemovePunctuation,
    RemoveStopwords,
    SpacyTokenizer,
    Token,
)

ZERO_WIDTH_SPACE = chr(0x200B)
BELL = chr(0x07)
BYTE_ORDER_MARK = chr(0xFEFF)
FULLWIDTH_RE = chr(0xFF52) + chr(0xFF45)
FI_LIGATURE = chr(0xFB01)
RIGHT_QUOTE = chr(0x2019)
SHARP_S = chr(0xDF)


def tok(text: str, lemma: str | None = None, **flags: bool) -> Token:
    return Token(text=text, lemma=lemma if lemma is not None else text, **flags)


def texts(tokens: list[Token]) -> list[str]:
    return [t.text for t in tokens]


# ------------------------------------------------------------------ CleanText


class TestCleanText:
    clean = CleanText(max_chars=50)

    def test_collapses_whitespace_and_trims(self) -> None:
        assert self.clean("  where   is\tmy\n order  ") == "where is my order"

    def test_removes_control_and_zero_width_characters(self) -> None:
        raw = f"re{ZERO_WIDTH_SPACE}fund{BELL} now{BYTE_ORDER_MARK}"
        assert self.clean(raw) == "re fund now"

    def test_normalizes_unicode_lookalikes(self) -> None:
        # Full-width letters and the "fi" ligature fold to plain ASCII.
        assert self.clean(f"{FULLWIDTH_RE}fund {FI_LIGATURE}le") == "refund file"

    def test_normalizes_curly_apostrophes(self) -> None:
        assert self.clean(f"can{RIGHT_QUOTE}t") == "can't"

    def test_truncates_long_input(self) -> None:
        assert len(self.clean("a" * 500)) == 50

    def test_empty_input(self) -> None:
        assert self.clean("   ") == ""


# ------------------------------------------------------------------ Lowercase


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Refund POLICY", "refund policy"),
        (f"Stra{SHARP_S}e", "strasse"),  # case-folding turns the German sharp s into "ss"
        ("already lower", "already lower"),
    ],
)
def test_lowercase(raw: str, expected: str) -> None:
    assert Lowercase()(raw) == expected


# ------------------------------------------------------------------ Tokenize


class TestSpacyTokenizer:
    def test_splits_words_and_punctuation(self, tokenizer: SpacyTokenizer) -> None:
        assert texts(tokenizer("where is my order?")) == ["where", "is", "my", "order", "?"]

    def test_splits_contractions(self, tokenizer: SpacyTokenizer) -> None:
        assert texts(tokenizer("it hasn't arrived")) == ["it", "has", "n't", "arrived"]

    def test_keeps_linguistic_flags(self, tokenizer: SpacyTokenizer) -> None:
        the, order, mark = tokenizer("the order!")
        assert the.is_stop
        assert not order.is_stop
        assert mark.is_punct

    def test_provides_lowercase_lemmas(self, tokenizer: SpacyTokenizer) -> None:
        assert [t.lemma for t in tokenizer("shoes were returned")] == ["shoe", "be", "return"]

    def test_batch_matches_single_calls(self, tokenizer: SpacyTokenizer) -> None:
        sentences = ["track my parcel", "refund please", ""]
        assert tokenizer.many(sentences) == [tokenizer(s) for s in sentences]


# ------------------------------------------------------------------ RemovePunctuation


def test_remove_punctuation_drops_symbols_and_spaces() -> None:
    tokens = [
        tok("order"),
        tok("?", is_punct=True),
        tok(" ", is_space=True),
        tok("--"),
        tok("10"),
    ]
    assert texts(RemovePunctuation()(tokens)) == ["order", "10"]


# ------------------------------------------------------------------ RemoveStopwords


class TestRemoveStopwords:
    def test_drops_stopwords(self) -> None:
        tokens = [tok("the", is_stop=True), tok("refund"), tok("is", is_stop=True)]
        assert texts(RemoveStopwords()(tokens)) == ["refund"]

    def test_keeps_negations_and_question_words(self) -> None:
        tokens = [
            tok("how", is_stop=True),
            tok("not", is_stop=True),
            tok("n't", lemma="not", is_stop=True),
            tok("arrived"),
        ]
        assert texts(RemoveStopwords()(tokens)) == ["how", "not", "n't", "arrived"]

    def test_custom_keep_list(self) -> None:
        tokens = [tok("how", is_stop=True), tok("why", is_stop=True)]
        assert texts(RemoveStopwords(keep=frozenset({"why"}))(tokens)) == ["why"]


# ------------------------------------------------------------------ Lemmatize


def test_lemmatize_replaces_text_with_lemma() -> None:
    tokens = [tok("returned", lemma="return"), tok("days", lemma="day")]
    assert texts(Lemmatize()(tokens)) == ["return", "day"]


def test_lemmatize_keeps_text_when_lemma_is_blank() -> None:
    assert texts(Lemmatize()([tok("sku123", lemma=" ")])) == ["sku123"]


# ------------------------------------------------------------------ NormalizeTokens


def test_normalize_tokens_trims_edges_and_drops_empty() -> None:
    tokens = [tok("'s"), tok("-order-"), tok("'"), tok("e-mail")]
    assert texts(NormalizeTokens()(tokens)) == ["s", "order", "e-mail"]
