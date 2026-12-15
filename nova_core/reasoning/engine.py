"""Unified Reasoning Engine facade for NOVA AI."""

from __future__ import annotations

from nova_core.coding.engine import CodingIntelligenceEngine
from nova_core.knowledge.graph import KnowledgeEngine
from nova_core.memory.manager import MemoryManager
from nova_core.reasoning.hypothetical import HypotheticalEngine
from nova_core.reasoning.logic_engine import LogicalAnalyticalEngine
from nova_core.reasoning.math_engine import MathematicalReasoningEngine
from nova_core.reasoning.planner import WorkflowExecutionTracker
from nova_core.reasoning.problem_solver import ProblemSolvingEngine
from nova_core.reasoning.reflective import ReflectiveEngine
from nova_core.reasoning.self_improvement import SelfImprovementEngine
from nova_core.types import QueryAnalysis, ReasoningBudget, ReasoningResult


class ReasoningEngine:
    """Facade coordinating Math, Logic, Problem Solving, Hypothetical, Reflective, and Self-Improvement engines."""

    def __init__(self, knowledge: KnowledgeEngine, memory: MemoryManager | None = None):
        self.knowledge = knowledge
        self.math = MathematicalReasoningEngine()
        self.logic = LogicalAnalyticalEngine(knowledge)
        self.hypothetical = HypotheticalEngine()
        self.reflective = ReflectiveEngine()
        self.coding = CodingIntelligenceEngine(memory) if memory else None
        self.problem_solver = ProblemSolvingEngine(self.math, self.coding) if self.coding else None
        self.self_improvement = SelfImprovementEngine(memory) if memory else None

    def solve_math(self, query: str, budget: ReasoningBudget | None = None) -> ReasoningResult:
        return self.math.solve(query, budget=budget)

    def solve_logic(self, analysis: QueryAnalysis, budget: ReasoningBudget) -> ReasoningResult:
        return self.logic.solve_logic(analysis, budget=budget)

    def simulate_hypothetical(self, query: str, budget: ReasoningBudget) -> ReasoningResult:
        return self.hypothetical.simulate(query, budget=budget)


__all__ = [
    "ReasoningEngine",
    "MathematicalReasoningEngine",
    "LogicalAnalyticalEngine",
    "HypotheticalEngine",
    "ProblemSolvingEngine",
    "ReflectiveEngine",
    "SelfImprovementEngine",
    "WorkflowExecutionTracker",
]
