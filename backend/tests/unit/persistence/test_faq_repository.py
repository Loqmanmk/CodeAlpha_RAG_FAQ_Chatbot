"""SqlFaqRepository against a real (temporary) SQLite database."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from app.core.exceptions import DuplicateQuestionError, NotFoundError
from app.domain.models import Faq, FaqCategory, FaqDraft
from app.persistence.db import create_db_engine
from app.persistence.faq_repository import SqlFaqRepository

SEED = [
    Faq(
        id=1,
        question="How do I track my order?",
        answer="Go to My Account.",
        category=FaqCategory.ORDERS,
        tags=("tracking",),
    ),
    Faq(
        id=2,
        question="What is your return policy?",
        answer="30 days, 100% refund.",
        category=FaqCategory.RETURNS,
        tags=("refund", "return-policy"),
    ),
    Faq(
        id=7,
        question="Do you ship_abroad?",
        answer="Yes, to 40 countries.",
        category=FaqCategory.SHIPPING,
    ),
]


def draft(question: str = "Can I pay with PayPal?", **overrides: object) -> FaqDraft:
    values: dict[str, object] = {
        "question": question,
        "answer": "Yes, PayPal is accepted.",
        "category": FaqCategory.PAYMENTS,
        "tags": ("paypal",),
    }
    return FaqDraft.model_validate(values | overrides)


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[SqlFaqRepository]:
    engine = create_db_engine(f"sqlite:///{tmp_path / 'repo.db'}")
    repository = SqlFaqRepository(engine)
    repository.seed(SEED)
    yield repository
    engine.dispose()


def ids(faqs: list[Faq]) -> list[int]:
    return [faq.id for faq in faqs]


def test_seed_keeps_ids_and_round_trips(repo: SqlFaqRepository) -> None:
    assert repo.search() == SEED
    assert repo.count() == 3


def test_seed_runs_only_once(repo: SqlFaqRepository) -> None:
    assert repo.seed(SEED) == 0
    assert repo.count() == 3


@pytest.mark.parametrize(
    ("query", "expected"),
    [
        ("TRACK", [1]),  # case-insensitive, question
        ("100%", [2]),  # answer; % is literal, not a wildcard
        ("return-policy", [2]),  # tags
        ("ship_abroad", [7]),  # _ is literal, not a wildcard
        ("%", [2]),
        ("   ", [1, 2, 7]),  # blank = no filter
        ("nothing like this", []),
    ],
)
def test_search_by_text(repo: SqlFaqRepository, query: str, expected: list[int]) -> None:
    assert ids(repo.search(query)) == expected


def test_search_by_category_and_text(repo: SqlFaqRepository) -> None:
    assert ids(repo.search(category=FaqCategory.RETURNS)) == [2]
    assert ids(repo.search("track", FaqCategory.RETURNS)) == []


def test_get_and_missing(repo: SqlFaqRepository) -> None:
    assert repo.get(2).question == "What is your return policy?"
    with pytest.raises(NotFoundError):
        repo.get(999)


def test_create_assigns_next_id(repo: SqlFaqRepository) -> None:
    created = repo.create(draft())
    assert created.id == 8
    assert repo.get(8) == created


def test_duplicate_question_is_rejected_case_insensitively(repo: SqlFaqRepository) -> None:
    with pytest.raises(DuplicateQuestionError):
        repo.create(draft("  how do I TRACK   my order? "))
    assert repo.count() == 3


def test_update_replaces_content(repo: SqlFaqRepository) -> None:
    updated = repo.update(1, draft("Where can I follow my parcel?", tags=("tracking", "parcel")))
    assert updated.id == 1
    assert repo.get(1).tags == ("tracking", "parcel")
    assert repo.get(1).category is FaqCategory.PAYMENTS


def test_update_can_keep_its_own_question(repo: SqlFaqRepository) -> None:
    assert repo.update(1, draft("How do I track my order?")).id == 1


def test_update_into_another_question_is_rejected(repo: SqlFaqRepository) -> None:
    with pytest.raises(DuplicateQuestionError):
        repo.update(1, draft("What is your return policy?"))
    assert repo.get(1).question == "How do I track my order?"


def test_update_missing(repo: SqlFaqRepository) -> None:
    with pytest.raises(NotFoundError):
        repo.update(999, draft())


def test_delete(repo: SqlFaqRepository) -> None:
    repo.delete(2)
    assert ids(repo.search()) == [1, 7]
    with pytest.raises(NotFoundError):
        repo.delete(2)


def test_faq_without_tags(repo: SqlFaqRepository) -> None:
    assert repo.get(7).tags == ()
