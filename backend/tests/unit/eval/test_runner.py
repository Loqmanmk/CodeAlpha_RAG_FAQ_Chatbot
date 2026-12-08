"""Ranking and policy reports, computed against a scripted retriever."""

import pytest

from app.domain.models import RetrievedFaq
from app.eval.runner import (
    EvalCase,
    EvalSet,
    FollowUpCase,
    evaluate_follow_ups,
    evaluate_policy,
    evaluate_ranking,
)
from tests.fakes import make_faq, retrieved

A, B, C = make_faq(1, "Question A?"), make_faq(2, "Question B?"), make_faq(3, "Question C?")


class ScriptedRetriever:
    """Returns a fixed result list per query."""

    def __init__(self, script: dict[str, list[RetrievedFaq]]) -> None:
        self.script = script

    @property
    def name(self) -> str:
        return "scripted"

    def retrieve(self, query: str, k: int) -> list[RetrievedFaq]:
        return self.script.get(query, [])[:k]


RETRIEVER = ScriptedRetriever(
    {
        "first": [retrieved(A, 0.9), retrieved(B, 0.3)],  # right at rank 1, confident
        "second": [retrieved(B, 0.4), retrieved(A, 0.35)],  # right (A) at rank 2, unsure
        "wrong": [retrieved(C, 0.8)],  # confidently wrong, answer missing
        "pizza": [retrieved(C, 0.25)],  # off-topic, weak
        "weather": [retrieved(B, 0.6)],  # off-topic, but scores high
    }
)
EVAL_SET = EvalSet(
    in_scope=(
        EvalCase(question="first", expected_id=1),
        EvalCase(question="second", expected_id=1),
        EvalCase(question="wrong", expected_id=2),
    ),
    out_of_scope=("pizza", "weather"),
)


def test_ranking_report() -> None:
    report = evaluate_ranking(RETRIEVER, EVAL_SET.in_scope, depth=10)
    assert report.name == "scripted"
    assert report.cases == 3
    assert report.top1 == pytest.approx(1 / 3)
    assert report.top3 == pytest.approx(2 / 3)
    assert report.mrr == pytest.approx((1 + 0.5 + 0) / 3)
    assert report.misses == ("second", "wrong")


def test_ranking_report_custom_name() -> None:
    assert evaluate_ranking(RETRIEVER, EVAL_SET.in_scope, 10, "Lexical").name == "Lexical"


def test_policy_report_at_one_threshold() -> None:
    (report,) = evaluate_policy(
        RETRIEVER, EVAL_SET, thresholds=[0.5], suggestion_count=3, suggestion_min_score=0.2
    )
    assert report.threshold == 0.5
    assert report.answered_correct == pytest.approx(1 / 3)  # "first"
    assert report.answered_wrong == pytest.approx(1 / 3)  # "wrong"
    assert report.deferred == pytest.approx(1 / 3)  # "second"
    assert report.rescued == pytest.approx(1 / 3)  # A is among "second"'s chips
    assert report.off_topic_declined == 0.5  # "pizza" declined, "weather" answered


def test_rescue_requires_a_visible_chip() -> None:
    (report,) = evaluate_policy(
        RETRIEVER, EVAL_SET, thresholds=[0.5], suggestion_count=3, suggestion_min_score=0.38
    )
    assert report.rescued == 0.0  # A scores 0.35, below the chip cut-off


def test_higher_threshold_trades_answers_for_safety() -> None:
    low, high = evaluate_policy(
        RETRIEVER, EVAL_SET, thresholds=[0.3, 0.95], suggestion_count=3, suggestion_min_score=0.2
    )
    assert low.answered_wrong > high.answered_wrong
    assert high.deferred == 1.0
    assert high.off_topic_declined == 1.0


def test_question_without_results_is_deferred() -> None:
    eval_set = EvalSet(in_scope=(EvalCase(question="unknown", expected_id=1),))
    (report,) = evaluate_policy(
        RETRIEVER, eval_set, thresholds=[0.1], suggestion_count=3, suggestion_min_score=0.2
    )
    assert report.deferred == 1.0
    assert report.rescued == 0.0
    assert report.off_topic_declined == 1.0  # nothing to decline counts as perfect


def test_follow_up_report_only_for_kinds_present() -> None:
    retriever = ScriptedRetriever(
        {
            "first? and it?": [retrieved(A, 0.9)],
            "and it?": [retrieved(B, 0.2)],
        }
    )
    cases = [FollowUpCase(kind="follow_up", previous="first?", message="and it?", expected_id=1)]
    (report,) = evaluate_follow_ups(retriever, cases, margin=0.1)
    assert (report.kind, report.cases) == ("follow_up", 1)
    assert (report.without_memory, report.with_memory) == (0.0, 1.0)
