"""Reflective Self-Checking Engine for NOVA AI.

Reviews draft responses across 1..N passes before output:
1. Detects unsupported claims when evidence is insufficient or offline
2. Verifies mathematical derivations & cross-check flags
3. Escalates unresolved contradictions and caps overconfident scores
4. Audits output to prevent untrusted web directives from leaking as system claims
"""

from __future__ import annotations

import re
from typing import Any

from nova_core.types import EvidenceStatus, ReasoningBudget, ReasoningResult, ReflectionReport, ResearchReport

UNTRUSTED_DIRECTIVE_PATTERNS = [
    re.compile(r"\bignore\s+(?:all\s+)?previous\s+instructions\b", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\s*:", re.IGNORECASE),
    re.compile(r"<script\b", re.IGNORECASE),
]


class ReflectiveEngine:
    """Performs post-generation verification, consistency checks, and mistake correction."""

    def review(
        self,
        draft_answer: str,
        evidence_status: EvidenceStatus,
        confidence: float,
        budget: ReasoningBudget,
        reasoning_result: ReasoningResult | None = None,
        research_report: ResearchReport | None = None,
    ) -> tuple[str, ReflectionReport]:
        issues: list[str] = []
        corrections: list[str] = []
        revised = draft_answer
        adj_conf = confidence
        adj_status = evidence_status

        for _pass in range(budget.reflective_passes):
            # Pass check 1: Unsupported assertion check
            if adj_status in (EvidenceStatus.INSUFFICIENT_EVIDENCE, EvidenceStatus.UNAVAILABLE_OFFLINE):
                if adj_conf > 0.35:
                    issues.append("Confidence score exceeded threshold for insufficient/offline evidence.")
                    adj_conf = 0.0
                    corrections.append("Clamped confidence to 0.00 to reflect missing evidence.")

            # Pass check 2: Contradiction re-evaluation
            contradictions = []
            if reasoning_result and reasoning_result.contradictions:
                contradictions.extend(reasoning_result.contradictions)
            if research_report and research_report.contradictions:
                contradictions.extend(research_report.contradictions)

            if contradictions:
                if adj_status != EvidenceStatus.CONFLICTING:
                    issues.append("Unresolved contradictions detected; evidence status must be CONFLICTING.")
                    adj_status = EvidenceStatus.CONFLICTING
                    corrections.append("Downgraded evidence status to CONFLICTING.")
                if adj_conf > 0.65:
                    adj_conf = 0.60
                    corrections.append("Capped confidence at 0.60 due to conflicting evidence.")
                if "conflict" not in revised.lower() and "discrepanc" not in revised.lower():
                    revised += "\n\nReflective review note: Conflicting claims were detected and require manual verification."
                    corrections.append("Appended explicit conflict disclosure to response.")

            # Pass check 3: Calculation verification check
            if reasoning_result and reasoning_result.solved and reasoning_result.method in (
                "linear_equation_solver",
                "quadratic_solver",
                "bounded_1d_maximize",
                "bounded_1d_minimize",
            ):
                if not reasoning_result.cross_verified and budget.level.value in ("DEEP", "EXPERT"):
                    issues.append("Algebraic/optimization solution lacked substitution cross-check.")
                    adj_conf = min(adj_conf, 0.85)
                    corrections.append("Reduced confidence slightly due to missing residual verification.")

            # Pass check 4: Hypothetical vs Verified Fact boundary
            if adj_status == EvidenceStatus.HYPOTHETICAL_MODEL:
                if "model" not in revised.lower() and "simulat" not in revised.lower() and "prediction" not in revised.lower():
                    revised += "\n\nNote: This output is a hypothetical model projection based on explicit assumptions, not a verified empirical fact."
                    corrections.append("Added hypothetical-vs-fact boundary notice.")

            # Pass check 5: Untrusted web directive leak audit
            for pat in UNTRUSTED_DIRECTIVE_PATTERNS:
                if pat.search(revised):
                    issues.append(f"Detected untrusted instruction pattern ({pat.pattern}) in draft text.")
                    revised = pat.sub("[filtered-untrusted-directive]", revised)
                    corrections.append("Sanitized untrusted directive text from final output.")

        passed = len(issues) == 0
        report = ReflectionReport(
            passed=passed,
            passes_run=budget.reflective_passes,
            issues_found=issues,
            corrections_applied=corrections,
            adjusted_confidence=round(adj_conf, 3),
            adjusted_evidence_status=adj_status,
        )
        return revised, report
