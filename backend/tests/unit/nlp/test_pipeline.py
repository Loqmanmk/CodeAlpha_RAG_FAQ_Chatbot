"""The full chain: the behaviour retrieval relies on."""

import pytest

from app.nlp.__main__ import main
from app.nlp.pipeline import PreprocessingPipeline

EXPECTED_STEPS = [
    "clean",
    "lowercase",
    "tokenize",
    "remove_punctuation",
    "remove_stopwords",
    "lemmatize",
    "normalize",
]


def test_steps_run_in_documented_order(pipeline: PreprocessingPipeline) -> None:
    assert pipeline.step_names == EXPECTED_STEPS


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("How do I return the shoes I bought?", ["how", "return", "shoe", "buy"]),
        ("Where's my ORDER??", ["where", "order"]),
        (
            "Can\N{RIGHT SINGLE QUOTATION MARK}t log in, my account is locked",
            ["not", "log", "account", "lock"],
        ),
        ("Returns, returned, returning", ["return", "return", "return"]),
    ],
)
def test_tokens(pipeline: PreprocessingPipeline, text: str, expected: list[str]) -> None:
    assert pipeline.tokens(text) == expected


def test_paraphrases_share_key_terms(pipeline: PreprocessingPipeline) -> None:
    faq = set(pipeline.tokens("How can I track my order?"))
    user = set(pipeline.tokens("tracking my orders"))
    assert {"track", "order"} <= faq & user


def test_only_stopwords_gives_no_terms(pipeline: PreprocessingPipeline) -> None:
    assert pipeline.tokens("a the of and") == []


def test_empty_and_whitespace(pipeline: PreprocessingPipeline) -> None:
    assert pipeline.tokens("") == []
    assert pipeline.tokens(" \n\t ") == []


def test_long_input_is_truncated(pipeline: PreprocessingPipeline) -> None:
    # The fixture caps input at 200 characters, so 1,000 words yield few terms.
    assert len(pipeline.tokens("refund " * 1000)) <= 200 // len("refund ") + 1


def test_normalize_joins_terms(pipeline: PreprocessingPipeline) -> None:
    assert pipeline.normalize("Tracking my orders!") == "track order"


def test_batch_matches_single_calls(pipeline: PreprocessingPipeline) -> None:
    sentences = ["Where is my parcel?", "Refund for damaged items", "", "How long is delivery?"]
    assert pipeline.tokens_many(sentences) == [pipeline.tokens(s) for s in sentences]


def test_trace_shows_every_step(pipeline: PreprocessingPipeline) -> None:
    trace = pipeline.trace("Shoes RETURNED!")
    assert [t.step for t in trace] == ["input", *EXPECTED_STEPS]
    assert trace[0].output == "Shoes RETURNED!"
    assert trace[-1].output == pipeline.tokens("Shoes RETURNED!")


def test_cli_prints_each_step(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["Where is my parcel?"]) == 0
    out = capsys.readouterr().out
    for step in EXPECTED_STEPS:
        assert step in out
