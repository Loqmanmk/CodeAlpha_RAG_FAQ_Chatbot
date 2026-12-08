"""The labelled questions must stay valid as the FAQ dataset evolves."""

from collections import Counter
from pathlib import Path

import pytest

from app.domain.models import Faq
from app.eval.runner import EvalSet, load_eval_set, load_follow_ups
from app.persistence.json_source import JsonFaqSource

MIN_IN_SCOPE = 40
MIN_OUT_OF_SCOPE = 5
MIN_CATEGORIES = 9


@pytest.fixture(scope="module")
def eval_set() -> EvalSet:
    return load_eval_set()


@pytest.fixture(scope="module")
def faqs_by_id() -> dict[int, Faq]:
    return {faq.id: faq for faq in JsonFaqSource(Path("data/faqs.json")).load()}


def test_enough_questions(eval_set: EvalSet) -> None:
    assert len(eval_set.in_scope) >= MIN_IN_SCOPE
    assert len(eval_set.out_of_scope) >= MIN_OUT_OF_SCOPE


def test_every_label_points_to_a_real_faq(eval_set: EvalSet, faqs_by_id: dict[int, Faq]) -> None:
    unknown = [c.expected_id for c in eval_set.in_scope if c.expected_id not in faqs_by_id]
    assert unknown == []


def test_questions_are_paraphrases_not_copies(
    eval_set: EvalSet, faqs_by_id: dict[int, Faq]
) -> None:
    # A copied FAQ question would inflate every score and hide real weaknesses.
    faq_questions = {faq.question.casefold().strip(" ?") for faq in faqs_by_id.values()}
    copies = [
        c.question for c in eval_set.in_scope if c.question.casefold().strip(" ?") in faq_questions
    ]
    assert copies == []


def test_every_category_is_covered(eval_set: EvalSet, faqs_by_id: dict[int, Faq]) -> None:
    categories = {faqs_by_id[c.expected_id].category for c in eval_set.in_scope}
    assert len(categories) >= MIN_CATEGORIES


def test_no_duplicate_questions(eval_set: EvalSet) -> None:
    counts = Counter(c.question.casefold() for c in eval_set.in_scope)
    assert [q for q, n in counts.items() if n > 1] == []


def test_follow_up_set_is_valid(faqs_by_id: dict[int, Faq]) -> None:
    cases = load_follow_ups().cases
    kinds = Counter(case.kind for case in cases)
    assert kinds["follow_up"] >= 10
    assert kinds["topic_switch"] >= 5
    assert [c.expected_id for c in cases if c.expected_id not in faqs_by_id] == []
