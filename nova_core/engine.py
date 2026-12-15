"""Core Orchestrator for NOVA AI.

Executes the explicit 9-stage internal thinking workflow:
QUESTION -> UNDERSTANDING -> TASK_DECOMPOSITION -> INFORMATION_RETRIEVAL ->
EVIDENCE_ANALYSIS -> LOGICAL_REASONING -> SOLUTION_GENERATION ->
SELF_CHECKING -> FINAL_ANSWER

Enforces configurable ReasoningLevel budgets (FAST, NORMAL, DEEP, EXPERT),
loop prevention, security bounds, reflective checking, and deterministic
self-improvement logging.
"""

from __future__ import annotations

import re
import time
import uuid
from typing import Any

from nova_core.coding.engine import CodingIntelligenceEngine
from nova_core.config import NovaConfig
from nova_core.knowledge.graph import KnowledgeEngine
from nova_core.language.generator import LanguageGenerationEngine
from nova_core.memory.manager import MemoryManager
from nova_core.providers.travelly import TravellyProvider
from nova_core.query.understanding import QueryUnderstandingEngine
from nova_core.reasoning.hypothetical import HypotheticalEngine
from nova_core.reasoning.logic_engine import LogicalAnalyticalEngine
from nova_core.reasoning.math_engine import MathematicalReasoningEngine
from nova_core.reasoning.planner import ReasoningBudgetExceeded, WorkflowExecutionTracker
from nova_core.reasoning.problem_solver import ProblemSolvingEngine
from nova_core.reasoning.reflective import ReflectiveEngine
from nova_core.reasoning.self_improvement import SelfImprovementEngine
from nova_core.research.retriever import IndependentResearchSystem
from nova_core.types import (
    REASONING_BUDGETS,
    EvidenceStatus,
    Intent,
    NovaResponse,
    QueryAnalysis,
    ReasoningBudget,
    ReasoningLevel,
    ReasoningResult,
    ResearchReport,
)


class NovaEngine:
    def __init__(self, config: NovaConfig | None = None, seed: bool = True):
        self.config = config or NovaConfig.from_env()
        self.memory = MemoryManager(
            db_path=self.config.db_path,
            cache_ttl_hours=self.config.cache_ttl_hours,
            seed=seed,
        )
        self.query_engine = QueryUnderstandingEngine()
        self.knowledge = KnowledgeEngine(self.memory)
        self.math_engine = MathematicalReasoningEngine()
        self.logic_engine = LogicalAnalyticalEngine(self.knowledge)
        self.hypothetical = HypotheticalEngine()
        self.coding = CodingIntelligenceEngine(self.memory)
        self.problem_solver = ProblemSolvingEngine(self.math_engine, self.coding)
        self.reflective = ReflectiveEngine()
        self.self_improvement = SelfImprovementEngine(self.memory)
        self.language = LanguageGenerationEngine()
        self.research = IndependentResearchSystem(self.config, self.memory, self.knowledge)
        self.travelly = TravellyProvider(self.config)

    def close(self) -> None:
        self.memory.close()

    def set_mode(self, mode: str) -> str:
        if mode in ("online", "offline"):
            self.config.mode = mode
        return self.config.mode

    def set_reasoning_level(self, level: str) -> ReasoningLevel:
        try:
            lvl = ReasoningLevel(level.strip().upper())
            self.config.reasoning_level = lvl
        except ValueError:
            pass
        return self.config.reasoning_level

    def process(
        self,
        user_query: str,
        conversation_id: str | None = None,
        mode_override: str | None = None,
        level_override: str | None = None,
    ) -> NovaResponse:
        start = time.perf_counter()
        if mode_override in ("online", "offline"):
            self.config.mode = mode_override

        level = self.config.reasoning_level
        if level_override:
            try:
                level = ReasoningLevel(level_override.strip().upper())
            except ValueError:
                pass
        budget = REASONING_BUDGETS[level]
        tracker = WorkflowExecutionTracker(budget)

        conv_id = conversation_id or f"conv_{uuid.uuid4().hex[:12]}"
        self.memory.ensure_conversation(conv_id)
        context = self.memory.get_context(conv_id)

        # Stage 1: QUESTION
        t0 = time.perf_counter()
        validated_input = user_query[: self.config.max_input_chars].strip()
        tracker.record_stage(
            "QUESTION",
            "Accepted and validated raw input against length/character security bounds.",
            f"Input length: {len(validated_input)} chars (level={level.value}).",
            depends_on=[],
            stage_start_perf=t0,
        )
        self.memory.append_message(conv_id, "user", validated_input)

        # Stage 2: UNDERSTANDING
        t1 = time.perf_counter()
        analysis = self.query_engine.analyze(validated_input, context=context, max_chars=self.config.max_input_chars)
        tracker.record_stage(
            "UNDERSTANDING",
            "Extracted intent, entities, keywords, relationships, and context references.",
            f"Intent={analysis.intent.value}, entities={analysis.entities[:3]}, missing={len(analysis.missing_info)}.",
            stage_start_perf=t1,
        )

        # Stage 3: TASK_DECOMPOSITION
        t2 = time.perf_counter()
        capped_tasks = analysis.sub_tasks[: budget.max_subtasks]
        learned_proc = self.self_improvement.find_matching_procedure(analysis.intent.value, analysis.resolved_query)
        tracker.record_stage(
            "TASK_DECOMPOSITION",
            f"Decomposed query into {len(capped_tasks)} bounded sub-task(s) (limit={budget.max_subtasks}).",
            (
                f"Reusing learned procedure `{learned_proc['method']}` (hits={learned_proc['success_count']})."
                if learned_proc
                else f"Sub-tasks: {capped_tasks}"
            ),
            stage_start_perf=t2,
        )

        # Stages 4–7: INFORMATION_RETRIEVAL -> EVIDENCE_ANALYSIS -> LOGICAL_REASONING -> SOLUTION_GENERATION
        try:
            draft_text, evidence_status, confidence, sub_trace, last_reasoning, last_research = self._execute_pipeline(
                analysis, capped_tasks, conv_id, budget, tracker
            )
        except ReasoningBudgetExceeded as exc:
            draft_text = (
                f"Reasoning stopped safely due to {level.value} execution limits: {exc}\n"
                "Increase thinking depth (DEEP or EXPERT) or simplify the request."
            )
            evidence_status = EvidenceStatus.INSUFFICIENT_EVIDENCE
            confidence = 0.0
            sub_trace = {"budget_exceeded": str(exc)}
            last_reasoning = None
            last_research = None

        # Stage 8: SELF_CHECKING (Reflective Reasoning)
        t8 = time.perf_counter()
        final_text, reflection = self.reflective.review(
            draft_answer=draft_text,
            evidence_status=evidence_status,
            confidence=confidence,
            budget=budget,
            reasoning_result=last_reasoning,
            research_report=last_research,
        )
        tracker.record_stage(
            "SELF_CHECKING",
            f"Executed {reflection.passes_run} reflective audit pass(es).",
            f"Passed={reflection.passed}, issues={len(reflection.issues_found)}, adjusted_conf={reflection.adjusted_confidence:.2f}.",
            stage_start_perf=t8,
        )

        # Stage 9: FINAL_ANSWER & Self-Improvement Evaluation Logging
        t9 = time.perf_counter()
        eval_id = self.self_improvement.record_evaluation(
            conversation_id=conv_id,
            query_text=validated_input,
            intent=analysis.intent.value,
            reasoning_level=level.value,
            evidence_status=reflection.adjusted_evidence_status.value,
            initial_confidence=confidence,
            reflection=reflection,
        )
        if last_reasoning and last_reasoning.solved:
            self.self_improvement.save_successful_procedure(
                intent=analysis.intent.value,
                query_text=analysis.resolved_query,
                method=last_reasoning.method,
                steps=last_reasoning.steps,
                latency_ms=tracker.elapsed_ms(),
            )
        tracker.record_stage(
            "FINAL_ANSWER",
            "Formatted final response and recorded evaluation in self-improvement memory.",
            f"Evaluation #{eval_id} stored; final status={reflection.adjusted_evidence_status.value}.",
            stage_start_perf=t9,
        )

        latency_ms = round((time.perf_counter() - start) * 1000.0, 2)
        trace = {
            "query_analysis": analysis.to_dict(),
            "workflow": tracker.to_dict(),
            "reflection": reflection.to_dict(),
            "evaluation_id": eval_id,
            "learned_procedure_match": learned_proc,
            "mode": self.config.mode,
            "reasoning_level": level.value,
            "latency_ms": latency_ms,
            "memory_stats": self.memory.get_stats(),
            **sub_trace,
        }

        self.memory.append_message(
            conv_id,
            "assistant",
            final_text,
            intent=analysis.intent.value,
            evidence_status=reflection.adjusted_evidence_status.value,
            trace=trace,
        )

        vars_update: dict[str, Any] = {}
        if last_reasoning and last_reasoning.solved and last_reasoning.answer_value:
            vars_update["last_result"] = last_reasoning.answer_value

        self.memory.update_context(
            conv_id,
            entities=analysis.entities or None,
            topic=analysis.entities[0] if analysis.entities else (analysis.keywords[0] if analysis.keywords else None),
            language=analysis.programming_language or None,
            last_intent=analysis.intent.value,
            variables_update=vars_update or None,
        )

        return NovaResponse(
            answer=final_text,
            conversation_id=conv_id,
            model="nova-1",
            intent=analysis.intent.value,
            reasoning_level=level.value,
            evidence_status=reflection.adjusted_evidence_status.value,
            confidence=reflection.adjusted_confidence,
            mode=self.config.mode,
            latency_ms=latency_ms,
            trace=trace,
        )

    def _execute_pipeline(
        self,
        analysis: QueryAnalysis,
        sub_tasks: list[str],
        conv_id: str,
        budget: ReasoningBudget,
        tracker: WorkflowExecutionTracker,
    ) -> tuple[str, EvidenceStatus, float, dict[str, Any], ReasoningResult | None, ResearchReport | None]:
        if analysis.intent == Intent.COMPLEX_MULTI_STEP and len(sub_tasks) > 1:
            sub_answers: list[str] = []
            sub_traces: list[dict[str, Any]] = []
            statuses: list[EvidenceStatus] = []
            confs: list[float] = []
            last_r: ReasoningResult | None = None
            last_res: ResearchReport | None = None
            ctx = self.memory.get_context(conv_id)

            for idx, task in enumerate(sub_tasks, start=1):
                tracker.check_guard(signature=f"subtask:{task.lower()}")
                sub_analysis = self.query_engine.analyze(task, context=ctx, max_chars=self.config.max_input_chars)
                ans, st, cf, tr, r_obj, res_obj = self._execute_single(sub_analysis, budget, tracker, prefix=f"T{idx}")
                sub_answers.append(f"Task {idx} ({task}):\n{ans}")
                sub_traces.append({"task": task, "intent": sub_analysis.intent.value, **tr})
                statuses.append(st)
                confs.append(cf)
                if r_obj:
                    last_r = r_obj
                if res_obj:
                    last_res = res_obj

            combined_status = statuses[0] if all(s == statuses[0] for s in statuses) else EvidenceStatus.CORROBORATED
            return "\n\n".join(sub_answers), combined_status, (min(confs) if confs else 0.5), {"sub_tasks": sub_traces}, last_r, last_res

        tracker.check_guard(signature=f"single:{analysis.resolved_query.lower()}")
        return self._execute_single(analysis, budget, tracker)

    def _execute_single(
        self,
        analysis: QueryAnalysis,
        budget: ReasoningBudget,
        tracker: WorkflowExecutionTracker,
        prefix: str = "",
    ) -> tuple[str, EvidenceStatus, float, dict[str, Any], ReasoningResult | None, ResearchReport | None]:
        intent = analysis.intent
        tag = f"[{prefix}] " if prefix else ""

        # Stage 4 & 5: Information Retrieval + Evidence Analysis (for knowledge/research/logic)
        terms = analysis.entities if analysis.entities else analysis.keywords
        t_ret = time.perf_counter()
        local_facts = self.knowledge.lookup(terms, limit=budget.max_sources + 2) if terms else []
        tracker.record_stage(
            "INFORMATION_RETRIEVAL",
            f"{tag}Queried local Knowledge Memory (and external research if applicable).",
            f"Retrieved {len(local_facts)} local knowledge triple(s).",
            stage_start_perf=t_ret,
        )

        # Handle System Capability
        if intent == Intent.SYSTEM_CAPABILITY:
            stats = self.memory.get_stats()
            t_sol = time.perf_counter()
            answer = (
                f"I am NOVA (model identifier: nova-1), an independent computational intelligence model operating in {self.config.mode} mode "
                f"at reasoning level {budget.level.value}.\n\n"
                "My thinking architecture executes a 9-stage pipeline—Question, Understanding, Task Decomposition, "
                "Information Retrieval, Evidence Analysis, Logical Reasoning, Solution Generation, Self-Checking, and Final Answer—"
                "across symbolic logic, AST mathematics, hypothetical simulations, multi-candidate problem solving, and deterministic coding, "
                "with zero pretrained neural language models.\n\n"
                f"Memory inventory: {stats['active_knowledge_triples']} knowledge triples, "
                f"{stats['learned_procedures']} learned procedures, {stats['answer_evaluations']} logged evaluations."
            )
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Generated architectural summary.", "Completed.", stage_start_perf=t_sol)
            return answer, EvidenceStatus.VERIFIED_DETERMINISTIC, 1.0, {"system": stats}, None, None

        # Handle Verified User Correction
        if intent == Intent.CORRECTION_FEEDBACK:
            t_sol = time.perf_counter()
            corr_body = re.sub(r"^correction\s*:\s*", "", analysis.raw_query, flags=re.IGNORECASE).strip()
            subj, pred, obj = ("", "", "")
            if analysis.relationships:
                subj, pred, obj = analysis.relationships[0]
            res = self.self_improvement.apply_verified_correction(
                query_text=analysis.resolved_query,
                correction_text=corr_body,
                subject=subj,
                predicate=pred,
                obj=obj,
            )
            answer = (
                f"Recorded verified correction in deterministic self-improvement memory: {corr_body}.\n"
                "Updated mistake-pattern tracking and knowledge triples (no neural fine-tuning performed)."
            )
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Applied verified correction.", "Updated rules & knowledge.", stage_start_perf=t_sol)
            return answer, EvidenceStatus.VERIFIED_DETERMINISTIC, 0.95, {"self_improvement": res}, None, None

        # Handle Knowledge Teaching
        if intent == Intent.KNOWLEDGE_TEACH:
            t_sol = time.perf_counter()
            if not analysis.relationships:
                return (
                    "To store a fact in knowledge memory, state a clear subject-predicate-object relation such as: 'Remember that Argon is a noble gas.'",
                    EvidenceStatus.INSUFFICIENT_EVIDENCE,
                    0.0,
                    {},
                    None,
                    None,
                )
            saved_ids: list[int] = []
            conflicts: list[str] = []
            for subj, pred, obj in analysis.relationships:
                fid, mem_conflicts = self.memory.add_fact(
                    subject=subj,
                    predicate=pred,
                    obj=obj,
                    source_name="User assertion (unverified)",
                    source_tier="user_input",
                    confidence=0.60,
                )
                saved_ids.append(fid)
                conflicts.extend(mem_conflicts)
            msg = f"Stored {len(saved_ids)} assertion(s) in knowledge memory as provisional user-provided records (confidence 0.60, distinct from corroborated truth)."
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Persisted triple(s) to Knowledge Memory.", f"IDs={saved_ids}, conflicts={len(conflicts)}.", stage_start_perf=t_sol)
            if conflicts:
                msg += "\n\nConflict warning:\n" + "\n".join(f"- {c}" for c in conflicts)
                return msg, EvidenceStatus.CONFLICTING, 0.50, {"saved_fact_ids": saved_ids, "contradictions": conflicts}, None, None
            return msg, EvidenceStatus.SINGLE_SOURCE, 0.60, {"saved_fact_ids": saved_ids}, None, None

        # Handle Memory & Self-Improvement Query
        if intent == Intent.MEMORY_QUERY:
            t_sol = time.perf_counter()
            stats = self.memory.get_stats()
            recent_facts = self.memory.list_all_facts(limit=5)
            lines = [
                f"Memory inventory ({stats['backend']}): {stats['active_knowledge_triples']} active facts, "
                f"{stats['learned_procedures']} saved procedures, {stats['answer_evaluations']} evaluations, {stats['mistake_patterns']} mistake patterns.",
                "",
                "Most recently updated knowledge triples:",
            ]
            for f in recent_facts:
                lines.append(f"- {f['subject']} {f['predicate']} {f['object']} [{f['source_name']}, conf={f['confidence']:.2f}]")
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Summarized memory & learning state.", "Completed.", stage_start_perf=t_sol)
            return "\n".join(lines), EvidenceStatus.CACHED_MEMORY, 1.0, {"memory_stats": stats}, None, None

        # Handle Hypothetical / What-If Simulation
        if intent == Intent.HYPOTHETICAL_SIMULATION:
            t_lr = time.perf_counter()
            res = self.hypothetical.simulate(analysis.resolved_query, budget=budget)
            tracker.record_stage("LOGICAL_REASONING", f"{tag}Constructed mathematical scenario model ({res.method}).", f"Solved={res.solved}, scenarios={len(res.scenarios)}.", stage_start_perf=t_lr)
            t_sol = time.perf_counter()
            text = self.language.from_reasoning(analysis.resolved_query, res)
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Formatted scenario table, assumptions, and limitations.", "Completed.", stage_start_perf=t_sol)
            return text, res.evidence_status, res.confidence, {"reasoning": res.to_dict()}, res, None

        # Handle Mathematical Reasoning
        if intent == Intent.MATH_COMPUTE:
            t_lr = time.perf_counter()
            res = self.math_engine.solve(analysis.resolved_query, budget=budget)
            tracker.record_stage("LOGICAL_REASONING", f"{tag}Executed deterministic math engine ({res.method}).", f"Solved={res.solved}, cross_verified={res.cross_verified}.", stage_start_perf=t_lr)
            t_sol = time.perf_counter()
            text = self.language.from_reasoning(analysis.resolved_query, res)
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Generated mathematical explanation.", "Completed.", stage_start_perf=t_sol)
            return text, res.evidence_status, res.confidence, {"reasoning": res.to_dict()}, res, None

        # Handle Logical Inference
        if intent == Intent.LOGICAL_INFERENCE:
            t_lr = time.perf_counter()
            res = self.logic_engine.solve_logic(analysis, budget=budget)
            tracker.record_stage("LOGICAL_REASONING", f"{tag}Executed symbolic forward chaining ({res.method}).", f"Solved={res.solved}, contradictions={len(res.contradictions)}.", stage_start_perf=t_lr)
            t_sol = time.perf_counter()
            text = self.language.from_reasoning(analysis.resolved_query, res)
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Generated deductive proof summary.", "Completed.", stage_start_perf=t_sol)
            return text, res.evidence_status, res.confidence, {"reasoning": res.to_dict()}, res, None

        # Handle Multi-Candidate Problem Solving
        if intent == Intent.PROBLEM_SOLVING:
            t_lr = time.perf_counter()
            res = self.problem_solver.solve(analysis.resolved_query, budget=budget, language_hint=analysis.programming_language)
            tracker.record_stage("LOGICAL_REASONING", f"{tag}Evaluated candidate problem-solving strategies.", f"Candidates={len(res.candidates_evaluated)}, solved={res.solved}.", stage_start_perf=t_lr)
            t_sol = time.perf_counter()
            text = self.language.from_reasoning(analysis.resolved_query, res)
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Selected best-supported solution.", "Completed.", stage_start_perf=t_sol)
            return text, res.evidence_status, res.confidence, {"reasoning": res.to_dict()}, res, None

        # Handle Coding Requests
        if intent == Intent.CODE_REQUEST:
            t_sol = time.perf_counter()
            code_res = self.coding.handle_request(analysis.resolved_query, language_hint=analysis.programming_language)
            text = self.language.from_code_result(code_res)
            status = EvidenceStatus.VERIFIED_DETERMINISTIC if code_res.validation_passed else EvidenceStatus.INSUFFICIENT_EVIDENCE
            conf = 1.0 if code_res.validation_passed else 0.2
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Synthesized and verified {code_res.language} code.", f"Passed={code_res.validation_passed}.", stage_start_perf=t_sol)
            return text, status, conf, {"coding": code_res.to_dict()}, None, None

        # Handle Travelly Provider
        if intent == Intent.TRAVEL_QUERY:
            t_sol = time.perf_counter()
            t_res = self.travelly.handle_travel_query(analysis.resolved_query)
            status = EvidenceStatus.SINGLE_SOURCE if t_res.get("available") else EvidenceStatus.INSUFFICIENT_EVIDENCE
            conf = 0.80 if t_res.get("available") else 0.0
            tracker.record_stage("SOLUTION_GENERATION", f"{tag}Queried isolated Travelly adapter.", f"Available={t_res.get('available')}.", stage_start_perf=t_sol)
            return t_res["message"], status, conf, {"travelly": t_res}, None, None

        # Default: FACTUAL_LOOKUP -> Research + Analytical Evidence Analysis + Synthesis
        report = self.research.research(
            analysis.resolved_query,
            entities=analysis.entities,
            keywords=analysis.keywords,
            budget=budget,
        )
        t_ea = time.perf_counter()
        evidence_analysis = self.logic_engine.analyze_evidence(analysis.resolved_query, report)
        tracker.record_stage(
            "EVIDENCE_ANALYSIS",
            f"{tag}Analyzed {evidence_analysis['source_count']} source(s), consensus, and gaps.",
            f"Consensus={evidence_analysis['consensus_level']}, injections_blocked={report.injection_attempts_blocked}.",
            stage_start_perf=t_ea,
        )

        t_sol = time.perf_counter()
        text = self.language.from_research_and_facts(
            analysis.resolved_query,
            report=report,
            local_facts=local_facts,
            mode=self.config.mode,
        )
        final_status = report.evidence_status
        final_conf = report.confidence
        if final_status in (EvidenceStatus.INSUFFICIENT_EVIDENCE, EvidenceStatus.UNAVAILABLE_OFFLINE) and local_facts:
            final_status = EvidenceStatus.CACHED_MEMORY
            final_conf = max(f.confidence for f in local_facts)
        tracker.record_stage("SOLUTION_GENERATION", f"{tag}Synthesized evidence-backed natural language answer.", "Completed.", stage_start_perf=t_sol)
        return text, final_status, final_conf, {
            "research": report.to_dict(),
            "evidence_analysis": evidence_analysis,
            "local_facts": [f.to_dict() for f in local_facts],
        }, None, report
