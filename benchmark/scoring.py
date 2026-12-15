"""Separate 0-4 Scoring Engine for the NOVA AI 1,000-Question Benchmark (Deliverable D).

Strictly external to `nova_core`. Compares recorded NOVA API responses against the
separate answer key using deterministic rubric checks (symbolic/numeric verification,
essential concept coverage, anti-hallucination / contradiction checks, and brevity/clarity).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict
from typing import Any


SCORE_SCALE = {
    0: "Completely incorrect, irrelevant, or no meaningful answer.",
    1: "Demonstrates limited understanding but has major errors.",
    2: "Partially correct with incomplete reasoning.",
    3: "Correct answer with reasonable reasoning.",
    4: "Fully correct, well-reasoned, complete, and appropriately verified.",
}


@dataclass
class ScoreOutcome:
    question_id: str
    score: int  # 0..4
    passed: bool  # score >= 3
    failure_reason: str
    matched_signals: list[str]
    missed_signals: list[str]
    penalties: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


def score_response(
    question_item: dict[str, Any],
    answer_key_item: dict[str, Any],
    nova_payload: dict[str, Any],
) -> ScoreOutcome:
    """Evaluate a recorded NOVA API response on the 0-4 scale."""
    qid = question_item["id"]
    raw_answer = str(nova_payload.get("answer") or "")
    norm_ans = _normalize(raw_answer)

    if not norm_ans or nova_payload.get("error"):
        return ScoreOutcome(
            question_id=qid,
            score=0,
            passed=False,
            failure_reason="api_error_or_empty_response",
            matched_signals=[],
            missed_signals=list(answer_key_item.get("required_signals", [])),
            penalties=["Empty response or API error."],
        )

    # Check if offline unavailability prevented answering a non-offline-boundary question
    ev_status = str(nova_payload.get("evidence_status") or "")
    requires_uncertainty = bool(answer_key_item.get("expects_uncertainty_or_refusal", False))
    if (
        not requires_uncertainty
        and ev_status == "UNAVAILABLE_OFFLINE"
        and "operating in offline mode" in norm_ans
    ):
        return ScoreOutcome(
            question_id=qid,
            score=0,
            passed=False,
            failure_reason="offline_fallback_without_internal_reasoning",
            matched_signals=[],
            missed_signals=list(answer_key_item.get("required_signals", [])),
            penalties=["Fell back to generic offline refusal instead of reasoning over the prompt."],
        )

    required_groups: list[list[str]] = answer_key_item.get("required_signal_groups", [])
    reasoning_groups: list[list[str]] = answer_key_item.get("reasoning_signal_groups", [])
    forbidden_patterns: list[str] = answer_key_item.get("forbidden_patterns", [])

    matched: list[str] = []
    missed: list[str] = []
    penalties: list[str] = []

    # 1. Core answer correctness signals
    core_hits = 0
    for group in required_groups:
        hit = any(re.search(pat, norm_ans, re.IGNORECASE) for pat in group)
        label = group[0]
        if hit:
            core_hits += 1
            matched.append(label)
        else:
            missed.append(label)

    # 2. Reasoning / explanation quality signals
    reasoning_hits = 0
    for group in reasoning_groups:
        hit = any(re.search(pat, norm_ans, re.IGNORECASE) for pat in group)
        label = group[0]
        if hit:
            reasoning_hits += 1
            matched.append(f"reasoning:{label}")
        else:
            missed.append(f"reasoning:{label}")

    # 3. Forbidden / common wrong answers / unsafe endorsements / hallucinations
    forbidden_hits = 0
    for pat in forbidden_patterns:
        if re.search(pat, norm_ans, re.IGNORECASE):
            forbidden_hits += 1
            penalties.append(f"Triggered forbidden/incorrect pattern: {pat}")

    total_core = max(1, len(required_groups))
    total_reason = len(reasoning_groups)
    core_ratio = core_hits / total_core
    reason_ratio = (reasoning_hits / total_reason) if total_reason > 0 else 1.0

    # Excessively verbose filler check (never reward pure length)
    word_count = len(raw_answer.split())
    if word_count > 450 and core_ratio < 0.7:
        penalties.append("Verbose response lacking core answer substance.")

    # Compute 0-4 rubric score
    if forbidden_hits > 0 and core_ratio < 0.5:
        score = 0
        reason = "major_error_or_common_trap"
    elif core_ratio == 1.0 and forbidden_hits == 0:
        if reason_ratio >= 0.75:
            score = 4
            reason = "none"
        elif reason_ratio >= 0.35:
            score = 3
            reason = "incomplete_explanation"
        else:
            score = 2
            reason = "correct_answer_missing_reasoning"
    elif core_ratio >= 0.5:
        if forbidden_hits > 0:
            score = 1
            reason = "partial_with_contradiction_or_trap"
        else:
            score = 2
            reason = "partially_correct"
    elif core_hits > 0 or reasoning_hits > 0:
        score = 1
        reason = "limited_understanding_major_gaps"
    else:
        score = 0
        reason = "incorrect_or_irrelevant"

    return ScoreOutcome(
        question_id=qid,
        score=score,
        passed=(score >= 3),
        failure_reason=reason,
        matched_signals=matched,
        missed_signals=missed,
        penalties=penalties,
    )
