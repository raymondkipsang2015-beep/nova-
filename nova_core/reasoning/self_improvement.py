"""Deterministic Self-Improvement Engine for NOVA AI.

IMPORTANT: Self-improvement in NOVA is strictly algorithmic and symbolic—never
neural-network training or fine-tuning. It operates via:
1. Answer self-evaluations (logging confidence, reflection findings, and outcomes)
2. Successful problem-solving procedure caching (reusing proven methods)
3. Verified user corrections (updating Knowledge Memory and tracking mistake patterns)
4. Recurring mistake pattern aggregation and rule recommendations
"""

from __future__ import annotations

import json
import re
from typing import Any

from nova_core.memory.db import utc_now_iso
from nova_core.memory.manager import MemoryManager
from nova_core.types import ReflectionReport


class SelfImprovementEngine:
    def __init__(self, memory: MemoryManager):
        self.memory = memory

    def normalize_problem_pattern(self, query: str) -> str:
        # Abstract numbers into <N> so structurally identical problems reuse learned procedures
        s = re.sub(r"\d+(?:\.\d+)?", "<N>", query.lower().strip())
        s = re.sub(r"\s+", " ", s)
        return s[:120]

    def record_evaluation(
        self,
        conversation_id: str,
        query_text: str,
        intent: str,
        reasoning_level: str,
        evidence_status: str,
        initial_confidence: float,
        reflection: ReflectionReport,
    ) -> int:
        now = utc_now_iso()
        cur = self.memory.conn.execute(
            """
            INSERT INTO answer_evaluations
            (conversation_id, query_text, intent, reasoning_level, evidence_status, initial_confidence, final_confidence, reflection_passed, issues_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                conversation_id,
                query_text,
                intent,
                reasoning_level,
                evidence_status,
                initial_confidence,
                reflection.adjusted_confidence,
                1 if reflection.passed else 0,
                json.dumps(reflection.issues_found),
                now,
            ),
        )
        self.memory.conn.commit()

        # Track recurring reflection issues as mistake patterns
        for issue in reflection.issues_found:
            self.record_mistake_pattern(
                pattern_key=re.sub(r"[^a-z0-9]+", "_", issue.lower()).strip("_")[:60],
                category="reflection_audit",
                description=issue,
                remediation_rule="Enforce stricter pre-return verification and confidence bounds.",
            )

        return int(cur.lastrowid)

    def save_successful_procedure(
        self,
        intent: str,
        query_text: str,
        method: str,
        steps: list[str],
        latency_ms: float,
    ) -> None:
        if not method or not steps:
            return
        pattern = self.normalize_problem_pattern(query_text)
        now = utc_now_iso()
        existing = self.memory.conn.execute(
            "SELECT id, success_count, avg_latency_ms FROM reasoning_procedures WHERE intent = ? AND problem_pattern = ? AND method = ?",
            (intent, pattern, method),
        ).fetchone()
        if existing:
            cnt = int(existing["success_count"]) + 1
            new_avg = ((float(existing["avg_latency_ms"]) * (cnt - 1)) + latency_ms) / cnt
            self.memory.conn.execute(
                """
                UPDATE reasoning_procedures
                SET success_count = ?, avg_latency_ms = ?, steps_json = ?, updated_at = ?
                WHERE id = ?
                """,
                (cnt, round(new_avg, 2), json.dumps(steps[:6]), now, existing["id"]),
            )
        else:
            self.memory.conn.execute(
                """
                INSERT INTO reasoning_procedures
                (intent, problem_pattern, method, steps_json, success_count, failure_count, avg_latency_ms, created_at, updated_at)
                VALUES (?, ?, ?, ?, 1, 0, ?, ?, ?)
                """,
                (intent, pattern, method, json.dumps(steps[:6]), round(latency_ms, 2), now, now),
            )
        self.memory.conn.commit()

    def find_matching_procedure(self, intent: str, query_text: str) -> dict[str, Any] | None:
        pattern = self.normalize_problem_pattern(query_text)
        row = self.memory.conn.execute(
            """
            SELECT * FROM reasoning_procedures
            WHERE intent = ? AND problem_pattern = ?
            ORDER BY success_count DESC LIMIT 1
            """,
            (intent, pattern),
        ).fetchone()
        if not row:
            return None
        d = dict(row)
        d["steps"] = json.loads(d.pop("steps_json") or "[]")
        return d

    def apply_verified_correction(
        self,
        query_text: str,
        correction_text: str,
        subject: str = "",
        predicate: str = "",
        obj: str = "",
        evaluation_id: int | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        if evaluation_id:
            self.memory.conn.execute(
                "UPDATE answer_evaluations SET user_verdict = 'corrected', correction_text = ? WHERE id = ?",
                (correction_text, evaluation_id),
            )
            self.memory.conn.commit()

        # Store verified correction in Knowledge Memory if structured triple provided or parsed
        fact_id = None
        conflicts: list[str] = []
        if subject and predicate and obj:
            fact_id, conflicts = self.memory.add_fact(
                subject=subject,
                predicate=predicate,
                obj=obj,
                source_name="Verified User Correction",
                source_tier="official",
                confidence=0.92,
            )

        pattern_key = f"correction_{re.sub(r'[^a-z0-9]+', '_', query_text.lower())[:45]}"
        self.record_mistake_pattern(
            pattern_key=pattern_key,
            category="verified_user_correction",
            description=f"Prior response for '{query_text[:80]}' corrected: {correction_text[:120]}",
            remediation_rule="Prefer updated knowledge triple and cross-check source date before answering.",
        )

        return {
            "learned": True,
            "mechanism": "deterministic_rule_and_knowledge_update",
            "fact_id": fact_id,
            "contradictions_resolved": conflicts,
            "timestamp": now,
        }

    def record_mistake_pattern(
        self,
        pattern_key: str,
        category: str,
        description: str,
        remediation_rule: str,
    ) -> None:
        now = utc_now_iso()
        existing = self.memory.conn.execute(
            "SELECT id, occurrences FROM mistake_patterns WHERE pattern_key = ?",
            (pattern_key,),
        ).fetchone()
        if existing:
            self.memory.conn.execute(
                "UPDATE mistake_patterns SET occurrences = occurrences + 1, last_seen_at = ?, description = ? WHERE id = ?",
                (now, description, existing["id"]),
            )
        else:
            self.memory.conn.execute(
                """
                INSERT INTO mistake_patterns (pattern_key, category, description, remediation_rule, occurrences, last_seen_at)
                VALUES (?, ?, ?, ?, 1, ?)
                """,
                (pattern_key, category, description, remediation_rule, now),
            )
        self.memory.conn.commit()

    def get_snapshot(self) -> dict[str, Any]:
        procedures = [
            {**dict(r), "steps": json.loads(r["steps_json"] or "[]")}
            for r in self.memory.conn.execute(
                "SELECT id, intent, problem_pattern, method, steps_json, success_count, failure_count, avg_latency_ms, updated_at FROM reasoning_procedures ORDER BY success_count DESC LIMIT 30"
            ).fetchall()
        ]
        evaluations = [
            {**dict(r), "issues": json.loads(r["issues_json"] or "[]")}
            for r in self.memory.conn.execute(
                "SELECT id, conversation_id, query_text, intent, reasoning_level, evidence_status, initial_confidence, final_confidence, reflection_passed, issues_json, user_verdict, correction_text, created_at FROM answer_evaluations ORDER BY id DESC LIMIT 30"
            ).fetchall()
        ]
        mistakes = [
            dict(r)
            for r in self.memory.conn.execute(
                "SELECT * FROM mistake_patterns ORDER BY occurrences DESC, last_seen_at DESC LIMIT 30"
            ).fetchall()
        ]
        return {
            "procedures": procedures,
            "evaluations": evaluations,
            "mistake_patterns": mistakes,
            "mechanism_note": "Deterministic symbolic procedure caching and rule refinement (no neural-network training).",
        }
