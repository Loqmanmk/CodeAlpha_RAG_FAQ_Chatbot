"""Run retrievers over the labelled questions and summarize the results."""

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.domain.interfaces import Retriever
from app.domain.models import ConversationTurn, RetrievedFaq
from app.eval.metrics import Rank, mean_reciprocal_rank, rank_of, top_k_accuracy
from app.services.conversation import retrieve_in_context

DEFAULT_QUESTIONS_PATH = Path(__file__).with_name("test_questions.json")


class EvalCase(BaseModel):
    """A user-style question and the FAQ that answers it."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    question: str = Field(min_length=3)
    expected_id: int = Field(gt=0)


class EvalSet(BaseModel):
    """In-scope cases (with an answer) and out-of-scope questions (without)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    description: str = ""
    in_scope: tuple[EvalCase, ...] = Field(min_length=1)
    out_of_scope: tuple[str, ...] = ()


def load_eval_set(path: Path = DEFAULT_QUESTIONS_PATH) -> EvalSet:
    """Read and validate the labelled questions."""
    return EvalSet.model_validate_json(path.read_bytes())


@dataclass(frozen=True, slots=True)
class RankingReport:
    """How well one retriever ranks the correct FAQ."""

    name: str
    cases: int
    top1: float
    top3: float
    mrr: float
    misses: tuple[str, ...]  # questions whose top-1 answer was wrong


@dataclass(frozen=True, slots=True)
class PolicyReport:
    """What users would actually see with a given confidence threshold."""

    threshold: float
    answered_correct: float  # share of in-scope questions answered with the right FAQ
    answered_wrong: float  # share of in-scope questions answered with a wrong FAQ (worst case)
    deferred: float  # share of in-scope questions given "Did you mean...?" instead
    rescued: float  # share of in-scope questions deferred, with the right FAQ among the chips
    off_topic_declined: float  # share of off-topic questions correctly not answered


def evaluate_ranking(
    retriever: Retriever,
    cases: Sequence[EvalCase],
    depth: int,
    name: str | None = None,
) -> RankingReport:
    """Top-1, Top-3 and MRR over ``cases``; ``depth`` = how many results to rank."""
    ranks: list[Rank] = []
    misses: list[str] = []
    for case in cases:
        rank = rank_of(case.expected_id, retriever.retrieve(case.question, depth))
        ranks.append(rank)
        if rank != 1:
            misses.append(case.question)
    return RankingReport(
        name=name or retriever.name,
        cases=len(cases),
        top1=top_k_accuracy(ranks, 1),
        top3=top_k_accuracy(ranks, 3),
        mrr=mean_reciprocal_rank(ranks),
        misses=tuple(misses),
    )


def evaluate_policy(
    retriever: Retriever,
    eval_set: EvalSet,
    thresholds: Sequence[float],
    suggestion_count: int,
    suggestion_min_score: float,
) -> list[PolicyReport]:
    """Simulate the answer/defer decision for each threshold (retrieves once)."""
    in_scope = [
        (case.expected_id, retriever.retrieve(case.question, suggestion_count))
        for case in eval_set.in_scope
    ]
    off_topic = [retriever.retrieve(q, 1) for q in eval_set.out_of_scope]
    return [_policy_at(t, suggestion_min_score, in_scope, off_topic) for t in thresholds]


def _policy_at(
    threshold: float,
    suggestion_min_score: float,
    in_scope: list[tuple[int, list[RetrievedFaq]]],
    off_topic: list[list[RetrievedFaq]],
) -> PolicyReport:
    correct = wrong = deferred = rescued = 0
    for expected_id, results in in_scope:
        best = results[0] if results else None
        if best is not None and best.score >= threshold:
            if best.faq.id == expected_id:
                correct += 1
            else:
                wrong += 1
        else:
            deferred += 1
            chips = [r for r in results if r.score >= suggestion_min_score]
            if rank_of(expected_id, chips) is not None:
                rescued += 1
    declined = sum(1 for results in off_topic if not results or results[0].score < threshold)
    total = len(in_scope)
    return PolicyReport(
        threshold=threshold,
        answered_correct=correct / total,
        answered_wrong=wrong / total,
        deferred=deferred / total,
        rescued=rescued / total,
        off_topic_declined=declined / len(off_topic) if off_topic else 1.0,
    )


# ------------------------------------------------------------------ follow-ups (memory)

FOLLOW_UPS_PATH = Path(__file__).with_name("follow_ups.json")
FollowUpKind = Literal["follow_up", "topic_switch"]


class FollowUpCase(BaseModel):
    """A two-turn conversation and the FAQ that answers its second message."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    kind: FollowUpKind
    previous: str = Field(min_length=3)
    message: str = Field(min_length=3)
    expected_id: int = Field(gt=0)


class FollowUpSet(BaseModel):
    """Follow-ups (need context) and topic switches (must ignore it)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    description: str = ""
    cases: tuple[FollowUpCase, ...] = Field(min_length=1)


def load_follow_ups(path: Path = FOLLOW_UPS_PATH) -> FollowUpSet:
    """Read and validate the two-turn conversations."""
    return FollowUpSet.model_validate_json(path.read_bytes())


@dataclass(frozen=True, slots=True)
class FollowUpReport:
    """Top-1 accuracy on the second message, without and with conversation memory."""

    kind: FollowUpKind
    cases: int
    without_memory: float
    with_memory: float


def evaluate_follow_ups(
    retriever: Retriever, cases: Sequence[FollowUpCase], margin: float
) -> list[FollowUpReport]:
    """Compare retrieval on the message alone vs. the contextualized message."""
    reports = []
    for kind in ("follow_up", "topic_switch"):
        group = [c for c in cases if c.kind == kind]
        if not group:
            continue
        alone = memory = 0
        for case in group:
            history = (ConversationTurn(question=case.previous, answer=""),)
            alone += _top1(retriever, case.message, case.expected_id)
            results, _ = retrieve_in_context(retriever, case.message, history, 1, margin)
            memory += int(bool(results) and results[0].faq.id == case.expected_id)
        reports.append(
            FollowUpReport(
                kind=kind,
                cases=len(group),
                without_memory=alone / len(group),
                with_memory=memory / len(group),
            )
        )
    return reports


def _top1(retriever: Retriever, query: str, expected_id: int) -> int:
    results = retriever.retrieve(query, 1)
    return int(bool(results) and results[0].faq.id == expected_id)
