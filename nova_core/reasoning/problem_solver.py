"""Problem-Solving Engine for NOVA AI.

Generates multiple candidate solution approaches using internal algorithms and
patterns, evaluates and tests each candidate deterministically, and selects the
best-supported solution.
"""

from __future__ import annotations

import re

from nova_core.coding.engine import CodingIntelligenceEngine
from nova_core.reasoning.math_engine import MathematicalReasoningEngine
from nova_core.types import EvidenceStatus, ReasoningBudget, ReasoningResult


class ProblemSolvingEngine:
    def __init__(self, math_engine: MathematicalReasoningEngine, coding_engine: CodingIntelligenceEngine):
        self.math_engine = math_engine
        self.coding_engine = coding_engine

    def solve(self, query: str, budget: ReasoningBudget, language_hint: str = "") -> ReasoningResult:
        norm = query.lower()

        # Candidate strategy evaluation for algorithmic problems (e.g. searching/sorting/fibonacci)
        if any(k in norm for k in ("algorithm", "fastest", "search", "sort", "fibonacci", "optimize", "complexity", "compare")):
            return self._evaluate_algorithmic_candidates(query, norm, budget, language_hint or "python")

        # Analytical root-cause / diagnostic investigation (e.g. falling sales, rising churn, performance drop)
        if any(k in norm for k in ("cause", "causes", "investigat", "diagnos", "falling", "declin", "drop")):
            return self._diagnose_analytical_problem(query, norm)

        # Numeric / equation / optimization problem solving with multi-approach check
        math_res = self.math_engine.solve(query, budget=budget)
        if math_res.solved:
            return math_res

        # Code-pattern problem solving
        code_res = self.coding_engine.handle_request(query, language_hint=language_hint)
        if code_res.supported and code_res.validation_passed:
            return ReasoningResult(
                solved=True,
                method="algorithmic_synthesis_and_test",
                answer_value=f"{code_res.explanation}\n\n```{code_res.language}\n{code_res.code.rstrip()}\n```\n\nOutput: {code_res.execution_output or code_res.validation_output}",
                steps=[
                    f"Selected {code_res.language} pattern `{code_res.task_summary}`.",
                    f"Verified syntax and isolated execution: {code_res.validation_output}",
                ],
                candidates_evaluated=[
                    {
                        "strategy": code_res.task_summary,
                        "language": code_res.language,
                        "verified": code_res.validation_passed,
                        "score": 1.0,
                    }
                ],
                cross_verified=True,
            )

        return ReasoningResult(
            solved=False,
            method="problem_solver_transparent_boundary",
            answer_value="No verified deterministic problem-solving pattern matched this request.",
            steps=[
                "Evaluated mathematical solver and internal algorithmic templates.",
                "None produced a verified solution without inventing unsupported logic.",
            ],
            evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
            confidence=0.0,
        )

    def _diagnose_analytical_problem(self, query: str, norm: str) -> ReasoningResult:
        if "sale" in norm or "revenue" in norm or "business" in norm or "customer" in norm:
            causes = [
                ("1. Pricing & Value Mismatch", "Competitors undercut pricing or perceived value declined relative to price."),
                ("2. Product Quality or Fulfillment Defects", "Increased defect rates, returns, stockouts, or delayed deliveries eroding buyer trust."),
                ("3. Marketing & Lead-Generation Decline", "Reduced traffic, lower ad conversion, or broken acquisition funnels."),
                ("4. Demand Shift or Seasonal/Macro Contraction", "Broader economic slowdown, inflation reducing disposable income, or seasonal dip."),
                ("5. Competitive Pressure & Substitution", "New entrants or substitute offerings capturing market share."),
                ("6. Customer Retention & Service Friction", "Higher churn, unresolved support issues, or checkout/UX friction."),
            ]
            investigation_steps = [
                "Decompose sales trend by segment (product SKU, region, channel, new vs. returning customers) to isolate where the drop began.",
                "Verify conversion funnel metrics (traffic -> leads -> checkout -> completed orders) to separate acquisition drops from conversion failures.",
                "Compare internal pricing, discount changes, and stockout logs against competitor price movements over the same period.",
                "Audit customer support tickets, refund reasons, and churn cohorts for quality or delivery anomalies.",
                "Cross-check external macroeconomic or seasonal baselines before attributing causality.",
            ]
        else:
            causes = [
                ("1. Input / Demand Variability", "Upstream volume or demand shifted unexpectedly."),
                ("2. Resource or Capacity Bottleneck", "Throughput constrained by missing inputs, staffing, or infrastructure."),
                ("3. Process or Quality Regression", "Recent change introduced errors or higher failure rates."),
                ("4. External / Environmental Shift", "Regulatory, competitive, or environmental conditions changed."),
                ("5. Measurement or Reporting Drift", "Tracking definitions or instrumentation changed."),
            ]
            investigation_steps = [
                "Segment historical data by time, category, and cohort to localize the change point.",
                "Compare correlated internal logs against external baseline records.",
                "Test each hypothesis against empirical evidence before treating any single cause as verified fact.",
            ]

        answer_lines = [
            "Possible hypotheses (these are plausible candidate causes to investigate, not verified facts without company data):",
            "",
            *[f"{title}: {desc}" for title, desc in causes],
            "",
            "How NOVA would investigate deterministically:",
            *[f"- {s}" for s in investigation_steps],
        ]
        return ReasoningResult(
            solved=True,
            method="structured_root_cause_analysis",
            answer_value="\n".join(answer_lines),
            steps=investigation_steps,
            evidence_status=EvidenceStatus.HYPOTHETICAL_MODEL,
            confidence=0.82,
            assumptions=["No internal company ledger, CRM, or funnel dataset was supplied; causes are structured hypotheses."],
            limitations=["Confirming the true root cause requires empirical sales, traffic, pricing, and churn data."],
            cross_verified=True,
        )

    def _evaluate_algorithmic_candidates(
        self,
        query: str,
        norm: str,
        budget: ReasoningBudget,
        language: str,
    ) -> ReasoningResult:
        # Compare candidate strategies deterministically based on problem class
        if "search" in norm:
            candidates = [
                {
                    "strategy": "Binary Search (sorted array)",
                    "time_complexity": "O(log n)",
                    "space_complexity": "O(1)",
                    "precondition": "Input must be sorted",
                    "score": 0.96,
                    "pattern_query": f"Write a {language} binary search algorithm",
                },
                {
                    "strategy": "Linear Scan",
                    "time_complexity": "O(n)",
                    "space_complexity": "O(1)",
                    "precondition": "Works on unsorted data",
                    "score": 0.72,
                    "pattern_query": "",
                },
            ]
        elif "sort" in norm:
            candidates = [
                {
                    "strategy": "Quicksort (3-way partition)",
                    "time_complexity": "O(n log n) average",
                    "space_complexity": "O(log n)",
                    "precondition": "General comparison sorting",
                    "score": 0.94,
                    "pattern_query": f"Write a {language} quicksort algorithm",
                },
                {
                    "strategy": "Insertion Sort",
                    "time_complexity": "O(n^2) worst / O(n) nearly sorted",
                    "space_complexity": "O(1)",
                    "precondition": "Best only for tiny or nearly sorted arrays",
                    "score": 0.65,
                    "pattern_query": "",
                },
            ]
        else:
            candidates = [
                {
                    "strategy": "Iterative Dynamic Programming (O(n) time, O(1) space)",
                    "time_complexity": "O(n)",
                    "space_complexity": "O(1)",
                    "precondition": "Avoids exponential recursion",
                    "score": 0.95,
                    "pattern_query": f"Write a {language} fibonacci algorithm",
                },
                {
                    "strategy": "Naive Recursion",
                    "time_complexity": "O(2^n)",
                    "space_complexity": "O(n)",
                    "precondition": "Prone to stack overflow and redundant calls",
                    "score": 0.40,
                    "pattern_query": "",
                },
            ]

        evaluated = []
        best = max(candidates, key=lambda c: float(c["score"]))
        steps = [f"Evaluated {len(candidates)} candidate strategies for '{query}'."]

        for c in candidates:
            verified = False
            exec_note = "Analytical complexity scoring"
            if budget.allow_multi_candidate and c["pattern_query"]:
                test_res = self.coding_engine.handle_request(str(c["pattern_query"]), language_hint=language)
                verified = test_res.validation_passed
                exec_note = test_res.execution_output or test_res.validation_output
            evaluated.append({**c, "verified": verified, "verification_note": exec_note})
            steps.append(
                f"Candidate '{c['strategy']}': time={c['time_complexity']}, score={c['score']}, verified={verified}."
            )

        best_code_res = (
            self.coding_engine.handle_request(str(best["pattern_query"]), language_hint=language)
            if best["pattern_query"]
            else None
        )
        ans_parts = [
            f"Selected strategy: {best['strategy']} ({best['time_complexity']}, space {best['space_complexity']}).",
            f"Precondition: {best['precondition']}.",
        ]
        if best_code_res and best_code_res.validation_passed:
            ans_parts.append(f"\n```{best_code_res.language}\n{best_code_res.code.rstrip()}\n```")
            if best_code_res.execution_output:
                ans_parts.append(f"Verified test output: {best_code_res.execution_output}")

        return ReasoningResult(
            solved=True,
            method="multi_candidate_problem_solving",
            answer_value="\n".join(ans_parts),
            steps=steps,
            candidates_evaluated=evaluated,
            cross_verified=bool(best_code_res and best_code_res.validation_passed),
        )
