"""The eval CLI, with a fake encoder so no model is downloaded."""

import pytest

from app.core.config import Settings
from app.eval import __main__ as cli
from app.eval.runner import EvalCase, EvalSet
from app.retrieval.embedding import EmbeddingRetriever
from tests.fakes import FakeEncoder

SMALL_SET = EvalSet(
    in_scope=(
        EvalCase(question="where is my parcel", expected_id=2),
        EvalCase(question="forgot my password", expected_id=36),
    ),
    out_of_scope=("tell me a joke",),
)


@pytest.fixture(autouse=True)
def fake_embeddings(monkeypatch: pytest.MonkeyPatch) -> None:
    def build(settings: Settings) -> EmbeddingRetriever:
        encoder = FakeEncoder(["track", "order", "password", "forgot", "parcel"])
        return EmbeddingRetriever(encoder, max_query_chars=200)

    monkeypatch.setattr(cli, "build_embedding", build)


def test_run_prints_every_section() -> None:
    output = cli.run(Settings(_env_file=None), SMALL_SET, cli.SECTIONS)
    assert "Evaluated on 2 paraphrased questions and 1 off-topic" in output
    assert "| Lexical (TF-IDF) |" in output
    assert "| Semantic (MiniLM) |" in output
    assert "| Hybrid (alpha=0.9) |" in output
    assert "| alpha=0.0 |" in output
    assert "| alpha=1.0 |" in output
    assert "0.45 (current)" in output
    assert "## Hybrid top-1 misses" in output
    assert "| Follow-ups (need the context) | 12 |" in output
    assert "| Topic switches (must ignore it) | 6 |" in output


def test_run_only_requested_sections() -> None:
    output = cli.run(Settings(_env_file=None), SMALL_SET, ["ranking"])
    assert "## Retrieval quality" in output
    assert "## Answer policy" not in output


def test_run_without_ranking_section() -> None:
    output = cli.run(Settings(_env_file=None), SMALL_SET, ["policy"])
    assert "## Answer policy" in output
    assert "## Retrieval quality" not in output


def test_main_prints_report(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(cli, "load_eval_set", lambda: SMALL_SET)
    monkeypatch.setattr(cli, "get_settings", lambda: Settings(_env_file=None))
    assert cli.main(["--section", "ranking"]) == 0
    assert "| Lexical (TF-IDF) |" in capsys.readouterr().out


def test_percent() -> None:
    assert cli.percent(0.8636) == "86.4%"
