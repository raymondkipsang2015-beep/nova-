"""Shared data structures, reasoning levels, and workflow traces for NOVA AI."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Intent(str, Enum):
    MATH_COMPUTE = "math_compute"
    LOGICAL_INFERENCE = "logical_inference"
    HYPOTHETICAL_SIMULATION = "hypothetical_simulation"
    PROBLEM_SOLVING = "problem_solving"
    FACTUAL_LOOKUP = "factual_lookup"
    CODE_REQUEST = "code_request"
    KNOWLEDGE_TEACH = "knowledge_teach"
    MEMORY_QUERY = "memory_query"
    CORRECTION_FEEDBACK = "correction_feedback"
    TRAVEL_QUERY = "travel_query"
    SYSTEM_CAPABILITY = "system_capability"
    COMPLEX_MULTI_STEP = "complex_multi_step"


class ReasoningLevel(str, Enum):
    FAST = "FAST"
    NORMAL = "NORMAL"
    DEEP = "DEEP"
    EXPERT = "EXPERT"


@dataclass(frozen=True)
class ReasoningBudget:
    level: ReasoningLevel
    max_steps: int
    max_subtasks: int
    max_sources: int
    max_inference_depth: int
    allow_web_research: bool
    allow_multi_candidate: bool
    reflective_passes: int
    max_compute_ms: float

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["level"] = self.level.value
        return d


REASONING_BUDGETS: dict[ReasoningLevel, ReasoningBudget] = {
    ReasoningLevel.FAST: ReasoningBudget(
        level=ReasoningLevel.FAST,
        max_steps=3,
        max_subtasks=1,
        max_sources=1,
        max_inference_depth=1,
        allow_web_research=False,
        allow_multi_candidate=False,
        reflective_passes=1,
        max_compute_ms=800.0,
    ),
    ReasoningLevel.NORMAL: ReasoningBudget(
        level=ReasoningLevel.NORMAL,
        max_steps=6,
        max_subtasks=3,
        max_sources=2,
        max_inference_depth=2,
        allow_web_research=True,
        allow_multi_candidate=False,
        reflective_passes=1,
        max_compute_ms=4000.0,
    ),
    ReasoningLevel.DEEP: ReasoningBudget(
        level=ReasoningLevel.DEEP,
        max_steps=12,
        max_subtasks=6,
        max_sources=4,
        max_inference_depth=4,
        allow_web_research=True,
        allow_multi_candidate=True,
        reflective_passes=2,
        max_compute_ms=8000.0,
    ),
    ReasoningLevel.EXPERT: ReasoningBudget(
        level=ReasoningLevel.EXPERT,
        max_steps=20,
        max_subtasks=8,
        max_sources=6,
        max_inference_depth=6,
        allow_web_research=True,
        allow_multi_candidate=True,
        reflective_passes=3,
        max_compute_ms=12000.0,
    ),
}


class EvidenceStatus(str, Enum):
    VERIFIED_DETERMINISTIC = "VERIFIED_DETERMINISTIC"
    CORROBORATED = "CORROBORATED"
    SINGLE_SOURCE = "SINGLE_SOURCE"
    CONFLICTING = "CONFLICTING"
    HYPOTHETICAL_MODEL = "HYPOTHETICAL_MODEL"
    CACHED_MEMORY = "CACHED_MEMORY"
    UNAVAILABLE_OFFLINE = "UNAVAILABLE_OFFLINE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


@dataclass
class QueryAnalysis:
    raw_query: str
    normalized_query: str
    resolved_query: str
    intent: Intent
    sub_tasks: list[str] = field(default_factory=list)
    keywords: list[str] = field(default_factory=list)
    entities: list[str] = field(default_factory=list)
    numbers: list[float] = field(default_factory=list)
    programming_language: str = ""
    relationships: list[tuple[str, str, str]] = field(default_factory=list)
    missing_info: list[str] = field(default_factory=list)
    context_resolved: bool = False
    is_question: bool = True

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["intent"] = self.intent.value
        return d


@dataclass
class WorkflowStageRecord:
    step_id: int
    stage: str
    description: str
    depends_on: list[int] = field(default_factory=list)
    status: str = "completed"
    cost_ms: float = 0.0
    output_summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class KnowledgeFact:
    id: int | None
    subject: str
    predicate: str
    obj: str
    source_name: str
    source_url: str = ""
    source_tier: str = "secondary"
    confidence: float = 0.7
    status: str = "active"
    created_at: str = ""
    updated_at: str = ""
    expires_at: str | None = None
    access_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class SourceRecord:
    name: str
    url: str
    tier: str
    snippet: str
    published_or_fetched: str
    quality_score: float

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ResearchReport:
    query: str
    online_used: bool
    from_cache: bool
    evidence_status: EvidenceStatus
    confidence: float
    summary: str
    sources: list[SourceRecord] = field(default_factory=list)
    contradictions: list[str] = field(default_factory=list)
    extracted_triples: list[tuple[str, str, str]] = field(default_factory=list)
    missing_information: list[str] = field(default_factory=list)
    injection_attempts_blocked: int = 0
    unavailable_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "online_used": self.online_used,
            "from_cache": self.from_cache,
            "evidence_status": self.evidence_status.value,
            "confidence": round(self.confidence, 3),
            "summary": self.summary,
            "sources": [s.to_dict() for s in self.sources],
            "contradictions": self.contradictions,
            "extracted_triples": self.extracted_triples,
            "missing_information": self.missing_information,
            "injection_attempts_blocked": self.injection_attempts_blocked,
            "unavailable_reason": self.unavailable_reason,
        }


@dataclass
class ReasoningResult:
    solved: bool
    method: str
    answer_value: str
    steps: list[str] = field(default_factory=list)
    evidence_status: EvidenceStatus = EvidenceStatus.VERIFIED_DETERMINISTIC
    confidence: float = 1.0
    contradictions: list[str] = field(default_factory=list)
    used_facts: list[dict[str, Any]] = field(default_factory=list)
    cross_verified: bool = False
    candidates_evaluated: list[dict[str, Any]] = field(default_factory=list)
    scenarios: list[dict[str, Any]] = field(default_factory=list)
    assumptions: list[str] = field(default_factory=list)
    limitations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["evidence_status"] = self.evidence_status.value
        return d


@dataclass
class ReflectionReport:
    passed: bool
    passes_run: int
    issues_found: list[str] = field(default_factory=list)
    corrections_applied: list[str] = field(default_factory=list)
    adjusted_confidence: float = 1.0
    adjusted_evidence_status: EvidenceStatus = EvidenceStatus.VERIFIED_DETERMINISTIC

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        d["adjusted_evidence_status"] = self.adjusted_evidence_status.value
        return d


@dataclass
class CodeResult:
    supported: bool
    language: str
    task_summary: str
    code: str = ""
    explanation: str = ""
    validation_passed: bool = False
    validation_output: str = ""
    execution_output: str = ""
    limitations_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class NovaResponse:
    answer: str
    conversation_id: str
    model: str = "nova-1"
    intent: str = ""
    reasoning_level: str = "NORMAL"
    evidence_status: str = ""
    confidence: float = 0.0
    mode: str = "online"
    latency_ms: float = 0.0
    trace: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
