"""Multi-Step Reasoning Planner & Execution Guard for NOVA AI.

Manages the 9-stage internal thinking workflow, enforces ReasoningBudget limits
(max_steps, max_compute_ms), prevents cyclic loops, and tracks dependency status.
"""

from __future__ import annotations

import time
from typing import Any

from nova_core.types import ReasoningBudget, WorkflowStageRecord


WORKFLOW_STAGES = [
    "QUESTION",
    "UNDERSTANDING",
    "TASK_DECOMPOSITION",
    "INFORMATION_RETRIEVAL",
    "EVIDENCE_ANALYSIS",
    "LOGICAL_REASONING",
    "SOLUTION_GENERATION",
    "SELF_CHECKING",
    "FINAL_ANSWER",
]


class ReasoningBudgetExceeded(RuntimeError):
    """Raised when a reasoning pipeline exceeds configured step, loop, or time budgets."""


class WorkflowExecutionTracker:
    """Tracks workflow execution stages, dependencies, loop guards, and compute cost."""

    def __init__(self, budget: ReasoningBudget):
        self.budget = budget
        self.start_time = time.perf_counter()
        self.stages: list[WorkflowStageRecord] = []
        self._visited_signatures: set[str] = set()
        self._step_counter = 0
        self.loop_prevented = False
        self.budget_capped = False

    def elapsed_ms(self) -> float:
        return round((time.perf_counter() - self.start_time) * 1000.0, 2)

    def check_guard(self, signature: str = "") -> None:
        if len(self.stages) >= self.budget.max_steps:
            self.budget_capped = True
            raise ReasoningBudgetExceeded(
                f"Reached step limit ({self.budget.max_steps}) for {self.budget.level.value} mode."
            )
        if self.elapsed_ms() > self.budget.max_compute_ms:
            self.budget_capped = True
            raise ReasoningBudgetExceeded(
                f"Exceeded computation time budget ({self.budget.max_compute_ms} ms) for {self.budget.level.value} mode."
            )
        if signature:
            if signature in self._visited_signatures:
                self.loop_prevented = True
                raise ReasoningBudgetExceeded(f"Infinite loop prevented on repeated task signature '{signature}'.")
            self._visited_signatures.add(signature)

    def record_stage(
        self,
        stage: str,
        description: str,
        output_summary: str,
        depends_on: list[int] | None = None,
        status: str = "completed",
        stage_start_perf: float | None = None,
    ) -> int:
        self._step_counter += 1
        cost = round((time.perf_counter() - stage_start_perf) * 1000.0, 2) if stage_start_perf else 0.0
        rec = WorkflowStageRecord(
            step_id=self._step_counter,
            stage=stage,
            description=description,
            depends_on=depends_on or ([self._step_counter - 1] if self._step_counter > 1 else []),
            status=status,
            cost_ms=cost,
            output_summary=output_summary,
        )
        self.stages.append(rec)
        return self._step_counter

    def to_dict(self) -> dict[str, Any]:
        return {
            "reasoning_level": self.budget.level.value,
            "budget": self.budget.to_dict(),
            "steps_executed": len(self.stages),
            "total_cost_ms": self.elapsed_ms(),
            "loop_prevented": self.loop_prevented,
            "budget_capped": self.budget_capped,
            "workflow": [s.to_dict() for s in self.stages],
        }
