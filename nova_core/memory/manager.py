"""Memory Manager for NOVA AI.

Maintains four independent, audited memory stores:
1. Knowledge Memory (structured triples with source, confidence, TTL, superseding)
2. Conversation Memory (sessions & turns with full traces)
3. Context Memory (active entities, topic, programming language, calculation variables)
4. Programming Memory (verified snippets, syntax validation status, reuse counts)
Plus a freshness-aware Research Cache.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any

from nova_core.memory.db import get_connection, init_schema, utc_now_iso
from nova_core.types import EvidenceStatus, KnowledgeFact, ResearchReport, SourceRecord


class MemoryManager:
    def __init__(self, db_path: str = "data/nova_memory.db", cache_ttl_hours: int = 24, seed: bool = True):
        self.db_path = db_path
        self.cache_ttl_hours = cache_ttl_hours
        self.conn: sqlite3.Connection = get_connection(db_path)
        init_schema(self.conn, seed=seed)

    def close(self) -> None:
        self.conn.close()

    # ------------------------------------------------------------------
    # 1. Knowledge Memory
    # ------------------------------------------------------------------
    def add_fact(
        self,
        subject: str,
        predicate: str,
        obj: str,
        source_name: str,
        source_url: str = "",
        source_tier: str = "secondary",
        confidence: float = 0.65,
        ttl_hours: int | None = None,
    ) -> tuple[int, list[str]]:
        """Insert or corroborate a factual triple; detect contradictions with existing active facts."""
        now_dt = datetime.now(timezone.utc)
        now = now_dt.isoformat()
        expires_at = (now_dt + timedelta(hours=ttl_hours)).isoformat() if ttl_hours else None

        contradictions: list[str] = []
        existing = self.conn.execute(
            """
            SELECT * FROM knowledge_triples
            WHERE LOWER(subject) = LOWER(?) AND LOWER(predicate) = LOWER(?) AND status = 'active'
            """,
            (subject.strip(), predicate.strip()),
        ).fetchall()

        for row in existing:
            if row["object"].strip().lower() == obj.strip().lower():
                # Corroboration: boost confidence (bounded at 0.99) and refresh timestamp
                new_conf = min(0.99, max(float(row["confidence"]), confidence) + 0.08)
                self.conn.execute(
                    """
                    UPDATE knowledge_triples
                    SET confidence = ?, updated_at = ?, access_count = access_count + 1
                    WHERE id = ?
                    """,
                    (new_conf, now, row["id"]),
                )
                self.conn.commit()
                return int(row["id"]), contradictions
            else:
                # Conflicting value for single-valued predicates vs multi-valued
                if predicate.lower() not in ("is_a", "uses", "has", "related_to"):
                    contradictions.append(
                        f"Existing fact ({row['source_name']}): '{row['subject']} {row['predicate']} {row['object']}' "
                        f"conflicts with new claim ({source_name}): '{subject} {predicate} {obj}'."
                    )
                    # If new source has much higher confidence & tier, supersede older unverified one
                    if confidence >= float(row["confidence"]) + 0.25:
                        self.conn.execute(
                            "UPDATE knowledge_triples SET status = 'superseded', updated_at = ? WHERE id = ?",
                            (now, row["id"]),
                        )

        cur = self.conn.execute(
            """
            INSERT INTO knowledge_triples
            (subject, predicate, object, source_name, source_url, source_tier, confidence, status, created_at, updated_at, expires_at, access_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, ?, 0)
            """,
            (
                subject.strip(),
                predicate.strip(),
                obj.strip(),
                source_name.strip(),
                source_url.strip(),
                source_tier,
                confidence,
                now,
                now,
                expires_at,
            ),
        )
        self.conn.commit()
        return int(cur.lastrowid), contradictions

    def query_facts(self, terms: list[str], limit: int = 12) -> list[KnowledgeFact]:
        noise_words = {
            "the", "a", "an", "is", "are", "was", "were", "in", "on", "of", "to",
            "for", "it", "this", "that", "what", "who", "how", "why", "where",
            "when", "does", "do", "can", "all", "some", "no", "if", "then",
            "nova", "test", "have", "has", "many", "much", "population",
        }
        cleaned_terms = [
            t.strip()
            for t in terms
            if t and len(t.strip()) >= 3 and t.strip().lower() not in noise_words
        ]
        if not cleaned_terms and terms:
            # Keep multi-word phrases even if they contain words like "The NOVA test city"
            cleaned_terms = [t.strip() for t in terms if t and len(t.strip().split()) >= 2]

        if not cleaned_terms:
            return []

        clauses = []
        params: list[Any] = []
        for t in cleaned_terms[:6]:
            like = f"%{t}%"
            clauses.append("(LOWER(subject) LIKE LOWER(?) OR LOWER(object) LIKE LOWER(?))")
            params.extend([like, like])
        sql = f"""
            SELECT * FROM knowledge_triples
            WHERE status = 'active' AND ({' OR '.join(clauses)})
            ORDER BY confidence DESC, access_count DESC
            LIMIT ?
        """
        params.append(limit)
        rows = self.conn.execute(sql, params).fetchall()

        now = utc_now_iso()
        facts: list[KnowledgeFact] = []
        valid_ids: list[int] = []
        for r in rows:
            if r["expires_at"] and r["expires_at"] < now:
                self.conn.execute("UPDATE knowledge_triples SET status = 'expired' WHERE id = ?", (r["id"],))
                continue
            valid_ids.append(int(r["id"]))
            facts.append(
                KnowledgeFact(
                    id=r["id"],
                    subject=r["subject"],
                    predicate=r["predicate"],
                    obj=r["object"],
                    source_name=r["source_name"],
                    source_url=r["source_url"],
                    source_tier=r["source_tier"],
                    confidence=float(r["confidence"]),
                    status=r["status"],
                    created_at=r["created_at"],
                    updated_at=r["updated_at"],
                    expires_at=r["expires_at"],
                    access_count=int(r["access_count"]),
                )
            )
        if valid_ids:
            placeholders = ",".join("?" for _ in valid_ids)
            self.conn.execute(
                f"UPDATE knowledge_triples SET access_count = access_count + 1 WHERE id IN ({placeholders})",
                valid_ids,
            )
        self.conn.commit()
        return facts

    def list_all_facts(self, limit: int = 100) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM knowledge_triples ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    def delete_fact(self, fact_id: int) -> bool:
        cur = self.conn.execute("DELETE FROM knowledge_triples WHERE id = ?", (fact_id,))
        self.conn.commit()
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # 2. Research Cache (freshness-gated)
    # ------------------------------------------------------------------
    def get_cached_research(self, query_normalized: str) -> ResearchReport | None:
        row = self.conn.execute(
            "SELECT * FROM research_cache WHERE query_normalized = ?",
            (query_normalized.strip(),),
        ).fetchone()
        if not row:
            return None

        now = utc_now_iso()
        if row["expires_at"] < now:
            return None

        self.conn.execute("UPDATE research_cache SET hit_count = hit_count + 1 WHERE id = ?", (row["id"],))
        self.conn.commit()

        sources_raw = json.loads(row["sources_json"])
        sources = [SourceRecord(**s) for s in sources_raw]
        contradictions = json.loads(row["contradictions_json"])
        return ResearchReport(
            query=query_normalized,
            online_used=False,
            from_cache=True,
            evidence_status=EvidenceStatus(row["evidence_status"]),
            confidence=float(row["confidence"]),
            summary=row["answer_summary"],
            sources=sources,
            contradictions=contradictions,
        )

    def save_research_cache(self, query_normalized: str, report: ResearchReport) -> None:
        if report.evidence_status in (EvidenceStatus.UNAVAILABLE_OFFLINE, EvidenceStatus.INSUFFICIENT_EVIDENCE):
            return
        now_dt = datetime.now(timezone.utc)
        expires = (now_dt + timedelta(hours=self.cache_ttl_hours)).isoformat()
        sources_json = json.dumps([s.to_dict() for s in report.sources])
        contradictions_json = json.dumps(report.contradictions)
        self.conn.execute(
            """
            INSERT INTO research_cache
            (query_normalized, answer_summary, evidence_status, confidence, sources_json, contradictions_json, created_at, expires_at, hit_count)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
            ON CONFLICT(query_normalized) DO UPDATE SET
                answer_summary = excluded.answer_summary,
                evidence_status = excluded.evidence_status,
                confidence = excluded.confidence,
                sources_json = excluded.sources_json,
                contradictions_json = excluded.contradictions_json,
                created_at = excluded.created_at,
                expires_at = excluded.expires_at
            """,
            (
                query_normalized.strip(),
                report.summary,
                report.evidence_status.value,
                report.confidence,
                sources_json,
                contradictions_json,
                now_dt.isoformat(),
                expires,
            ),
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # 3. Conversation & Context Memory
    # ------------------------------------------------------------------
    def ensure_conversation(self, conversation_id: str, title: str = "NOVA Session") -> None:
        now = utc_now_iso()
        self.conn.execute(
            """
            INSERT OR IGNORE INTO conversations (id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            """,
            (conversation_id, title, now, now),
        )
        self.conn.execute(
            """
            INSERT OR IGNORE INTO context_memory (conversation_id, active_entities_json, active_topic, active_language, last_intent, variables_json, updated_at)
            VALUES (?, '[]', '', '', '', '{}', ?)
            """,
            (conversation_id, now),
        )
        self.conn.commit()

    def append_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        intent: str = "",
        evidence_status: str = "",
        trace: dict[str, Any] | None = None,
    ) -> None:
        self.ensure_conversation(conversation_id)
        now = utc_now_iso()
        self.conn.execute(
            """
            INSERT INTO conversation_messages (conversation_id, role, content, intent, evidence_status, trace_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (conversation_id, role, content, intent, evidence_status, json.dumps(trace or {}), now),
        )
        self.conn.execute("UPDATE conversations SET updated_at = ? WHERE id = ?", (now, conversation_id))
        self.conn.commit()

    def get_conversation_history(self, conversation_id: str, limit: int = 30) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            """
            SELECT id, role, content, intent, evidence_status, trace_json, created_at
            FROM conversation_messages
            WHERE conversation_id = ?
            ORDER BY id DESC LIMIT ?
            """,
            (conversation_id, limit),
        ).fetchall()
        out = []
        for r in reversed(rows):
            d = dict(r)
            d["trace"] = json.loads(d.pop("trace_json") or "{}")
            out.append(d)
        return out

    def get_context(self, conversation_id: str) -> dict[str, Any]:
        self.ensure_conversation(conversation_id)
        row = self.conn.execute(
            "SELECT * FROM context_memory WHERE conversation_id = ?",
            (conversation_id,),
        ).fetchone()
        return {
            "conversation_id": conversation_id,
            "active_entities": json.loads(row["active_entities_json"]),
            "active_topic": row["active_topic"],
            "active_language": row["active_language"],
            "last_intent": row["last_intent"],
            "variables": json.loads(row["variables_json"]),
            "updated_at": row["updated_at"],
        }

    def update_context(
        self,
        conversation_id: str,
        entities: list[str] | None = None,
        topic: str | None = None,
        language: str | None = None,
        last_intent: str | None = None,
        variables_update: dict[str, Any] | None = None,
    ) -> None:
        ctx = self.get_context(conversation_id)
        new_entities = entities if entities else ctx["active_entities"]
        new_topic = topic if topic else ctx["active_topic"]
        new_lang = language if language else ctx["active_language"]
        new_intent = last_intent if last_intent else ctx["last_intent"]
        vars_dict = ctx["variables"]
        if variables_update:
            vars_dict.update(variables_update)

        now = utc_now_iso()
        self.conn.execute(
            """
            UPDATE context_memory
            SET active_entities_json = ?, active_topic = ?, active_language = ?, last_intent = ?, variables_json = ?, updated_at = ?
            WHERE conversation_id = ?
            """,
            (
                json.dumps(new_entities[:6]),
                new_topic,
                new_lang,
                new_intent,
                json.dumps(vars_dict),
                now,
                conversation_id,
            ),
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # 4. Programming Memory
    # ------------------------------------------------------------------
    def save_programming_snippet(
        self,
        language: str,
        task_key: str,
        code_snippet: str,
        validation_status: str,
        notes: str = "",
    ) -> None:
        now = utc_now_iso()
        existing = self.conn.execute(
            "SELECT id FROM programming_memory WHERE language = ? AND task_key = ?",
            (language, task_key),
        ).fetchone()
        if existing:
            self.conn.execute(
                """
                UPDATE programming_memory
                SET code_snippet = ?, validation_status = ?, notes = ?, usage_count = usage_count + 1, updated_at = ?
                WHERE id = ?
                """,
                (code_snippet, validation_status, notes, now, existing["id"]),
            )
        else:
            self.conn.execute(
                """
                INSERT INTO programming_memory (language, task_key, code_snippet, validation_status, notes, usage_count, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 1, ?, ?)
                """,
                (language, task_key, code_snippet, validation_status, notes, now, now),
            )
        self.conn.commit()

    def list_programming_memory(self, limit: int = 50) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM programming_memory ORDER BY updated_at DESC LIMIT ?",
            (limit,),
        ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Memory Diagnostics & Snapshot
    # ------------------------------------------------------------------
    def get_stats(self) -> dict[str, Any]:
        k_count = self.conn.execute("SELECT COUNT(*) AS c FROM knowledge_triples WHERE status = 'active'").fetchone()["c"]
        c_count = self.conn.execute("SELECT COUNT(*) AS c FROM conversations").fetchone()["c"]
        m_count = self.conn.execute("SELECT COUNT(*) AS c FROM conversation_messages").fetchone()["c"]
        p_count = self.conn.execute("SELECT COUNT(*) AS c FROM programming_memory").fetchone()["c"]
        r_count = self.conn.execute("SELECT COUNT(*) AS c FROM research_cache").fetchone()["c"]
        proc_count = self.conn.execute("SELECT COUNT(*) AS c FROM reasoning_procedures").fetchone()["c"]
        eval_count = self.conn.execute("SELECT COUNT(*) AS c FROM answer_evaluations").fetchone()["c"]
        mistake_count = self.conn.execute("SELECT COUNT(*) AS c FROM mistake_patterns").fetchone()["c"]
        return {
            "active_knowledge_triples": k_count,
            "conversations": c_count,
            "messages": m_count,
            "programming_snippets": p_count,
            "cached_research_entries": r_count,
            "learned_procedures": proc_count,
            "answer_evaluations": eval_count,
            "mistake_patterns": mistake_count,
            "backend": "sqlite3",
            "postgres_migration_ready": True,
        }
