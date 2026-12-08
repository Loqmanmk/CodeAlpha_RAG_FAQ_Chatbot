"""Measure retrieval quality and the answer policy on paraphrased questions.

Usage (inside the backend container):
    python -m app.eval                 # all reports
    python -m app.eval --section ranking

Prints Markdown tables, ready to paste into the README.
"""

import argparse
import math
import sys
from collections.abc import Sequence

from app.core.config import Settings, get_settings
from app.domain.interfaces import IndexedRetriever
from app.eval.runner import (
    EvalSet,
    FollowUpReport,
    FollowUpSet,
    PolicyReport,
    RankingReport,
    evaluate_follow_ups,
    evaluate_policy,
    evaluate_ranking,
    load_eval_set,
    load_follow_ups,
)
from app.nlp.factory import build_preprocessor
from app.persistence.json_source import JsonFaqSource
from app.retrieval.factory import build_embedding, build_tfidf
from app.retrieval.hybrid import HybridRetriever, WeightedRetriever

ALPHAS = tuple(round(step / 10, 1) for step in range(11))
THRESHOLDS = (0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60)
SECTIONS = ("ranking", "alpha", "policy", "follow_ups", "misses")


def percent(value: float) -> str:
    """0.8636 -> '86.4%'."""
    return f"{value * 100:.1f}%"


def hybrid_of(
    semantic: IndexedRetriever, lexical: IndexedRetriever, alpha: float, candidate_k: int
) -> HybridRetriever:
    """Blend already-indexed children (no re-embedding per alpha)."""
    return HybridRetriever(
        [WeightedRetriever(semantic, alpha), WeightedRetriever(lexical, 1 - alpha)],
        candidate_k=candidate_k,
    )


def ranking_table(reports: Sequence[RankingReport]) -> str:
    """Markdown table: one row per retriever."""
    lines = ["| Retriever | Top-1 | Top-3 | MRR |", "|---|---|---|---|"]
    lines += [
        f"| {r.name} | {percent(r.top1)} | {percent(r.top3)} | {r.mrr:.3f} |" for r in reports
    ]
    return "\n".join(lines)


def policy_table(reports: Sequence[PolicyReport], current: float) -> str:
    """Markdown table: one row per confidence threshold."""
    lines = [
        "| Threshold | Answered correctly | Answered wrongly | Deferred | "
        "...right FAQ in chips | Off-topic declined |",
        "|---|---|---|---|---|---|",
    ]
    for r in reports:
        marker = " (current)" if math.isclose(r.threshold, current) else ""
        lines.append(
            f"| {r.threshold:.2f}{marker} | {percent(r.answered_correct)} | "
            f"{percent(r.answered_wrong)} | {percent(r.deferred)} | {percent(r.rescued)} | "
            f"{percent(r.off_topic_declined)} |"
        )
    return "\n".join(lines)


def run(
    settings: Settings,
    eval_set: EvalSet,
    sections: Sequence[str],
    follow_up_set: FollowUpSet | None = None,
) -> str:
    """Build the retrievers once and produce the requested reports."""
    faqs = JsonFaqSource(settings.faq_seed_path).load()
    lexical = build_tfidf(settings, build_preprocessor(settings))
    semantic = build_embedding(settings)
    lexical.rebuild(faqs)
    semantic.rebuild(faqs)
    alpha, pool = settings.hybrid_alpha, settings.hybrid_candidate_k
    hybrid = hybrid_of(semantic, lexical, alpha, pool)
    depth, cases = len(faqs), eval_set.in_scope

    out = [
        f"Evaluated on {len(cases)} paraphrased questions and {len(eval_set.out_of_scope)} "
        f"off-topic questions against {len(faqs)} FAQs.\n"
    ]
    if "ranking" in sections:
        reports = [
            evaluate_ranking(lexical, cases, depth, "Lexical (TF-IDF)"),
            evaluate_ranking(semantic, cases, depth, "Semantic (MiniLM)"),
            evaluate_ranking(hybrid, cases, depth, f"Hybrid (alpha={alpha})"),
        ]
        out += ["## Retrieval quality\n", ranking_table(reports), ""]
    if "alpha" in sections:
        sweep = [
            evaluate_ranking(hybrid_of(semantic, lexical, a, pool), cases, depth, f"alpha={a}")
            for a in ALPHAS
        ]
        out += [
            "## Hybrid weight sweep (alpha = share of semantic score)\n",
            ranking_table(sweep),
            "",
        ]
    if "policy" in sections:
        policy = evaluate_policy(
            hybrid, eval_set, THRESHOLDS, settings.suggestion_count, settings.suggestion_min_score
        )
        out += [
            "## Answer policy (hybrid)\n",
            policy_table(policy, settings.confidence_threshold),
            "",
        ]
    if "follow_ups" in sections:
        follow_up_cases = (follow_up_set or load_follow_ups()).cases
        follow_ups = evaluate_follow_ups(hybrid, follow_up_cases, settings.memory_context_margin)
        out += [
            "## Conversation memory (hybrid, Top-1 on the second message)\n",
            follow_up_table(follow_ups),
            "",
        ]
    if "misses" in sections:
        misses = evaluate_ranking(hybrid, cases, depth).misses
        out += ["## Hybrid top-1 misses\n", *(f"- {q}" for q in misses), ""]
    return "\n".join(out)


def follow_up_table(reports: Sequence[FollowUpReport]) -> str:
    """Markdown table: follow-ups and topic switches, without and with memory."""
    labels = {
        "follow_up": "Follow-ups (need the context)",
        "topic_switch": "Topic switches (must ignore it)",
    }
    lines = ["| Conversation | Cases | Without memory | With memory |", "|---|---|---|---|"]
    lines += [
        f"| {labels[r.kind]} | {r.cases} | {percent(r.without_memory)} | {percent(r.with_memory)} |"
        for r in reports
    ]
    return "\n".join(lines)


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(prog="python -m app.eval", description=__doc__)
    parser.add_argument(
        "--section",
        choices=SECTIONS,
        action="append",
        help="report to print (repeatable); default: all",
    )
    args = parser.parse_args(argv)
    print(run(get_settings(), load_eval_set(), args.section or SECTIONS))
    return 0


if __name__ == "__main__":
    sys.exit(main())
