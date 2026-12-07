"""The seed dataset and its loader."""

import json
from pathlib import Path

import pytest

from app.core.exceptions import InvalidDatasetError
from app.domain.models import Faq, FaqCategory
from app.persistence.json_source import JsonFaqSource

SEED = Path("data/faqs.json")
MIN_FAQS = 60


@pytest.fixture(scope="module")
def faqs() -> list[Faq]:
    return list(JsonFaqSource(SEED).load())


def write(tmp_path: Path, records: object) -> Path:
    path = tmp_path / "faqs.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    return path


def record(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": 1,
        "question": "Where is my order?",
        "answer": "Check My Account > Orders.",
        "category": "orders",
        "tags": ["tracking"],
    }
    return base | overrides


# ------------------------------------------------------------------ seed dataset


def test_seed_has_enough_faqs(faqs: list[Faq]) -> None:
    assert len(faqs) >= MIN_FAQS


def test_seed_covers_every_category(faqs: list[Faq]) -> None:
    assert {f.category for f in faqs} == set(FaqCategory)


def test_seed_ids_are_sequential(faqs: list[Faq]) -> None:
    assert [f.id for f in faqs] == list(range(1, len(faqs) + 1))


def test_seed_every_faq_is_tagged(faqs: list[Faq]) -> None:
    assert all(f.tags for f in faqs)


# ------------------------------------------------------------------ loader


def test_loader_normalizes_tags(tmp_path: Path) -> None:
    faq = JsonFaqSource(write(tmp_path, [record(tags=["  Tracking "])])).load()[0]
    assert faq.tags == ("tracking",)


def test_missing_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(InvalidDatasetError, match="not readable"):
        JsonFaqSource(tmp_path / "nope.json").load()


def test_malformed_json_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "faqs.json"
    path.write_text("[{", encoding="utf-8")
    with pytest.raises(InvalidDatasetError, match="invalid"):
        JsonFaqSource(path).load()


@pytest.mark.parametrize(
    "bad",
    [
        {"category": "weather"},
        {"question": ""},
        {"id": 0},
        {"tags": ["has space"]},
        {"unexpected": "field"},
    ],
)
def test_invalid_records_are_rejected(tmp_path: Path, bad: dict[str, object]) -> None:
    with pytest.raises(InvalidDatasetError, match="invalid"):
        JsonFaqSource(write(tmp_path, [record(**bad)])).load()


def test_duplicate_ids_are_rejected(tmp_path: Path) -> None:
    path = write(tmp_path, [record(), record(question="Another question?")])
    with pytest.raises(InvalidDatasetError, match=r"ids=\[1\]"):
        JsonFaqSource(path).load()


def test_duplicate_questions_are_rejected(tmp_path: Path) -> None:
    path = write(tmp_path, [record(), record(id=2, question="  WHERE is my order? ")])
    with pytest.raises(InvalidDatasetError, match="questions="):
        JsonFaqSource(path).load()


def test_dataset_error_hides_detail_from_clients() -> None:
    error = InvalidDatasetError("path /secret/file broken")
    assert "secret" not in error.message
    assert str(error) == "path /secret/file broken"
