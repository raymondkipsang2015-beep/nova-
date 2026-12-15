"""Knowledge Engine for NOVA AI.

Provides structured knowledge graph lookup, transitive inference chains,
fact comparison, and heuristic triple extraction from verified summaries.
"""

from __future__ import annotations

import re

from nova_core.memory.manager import MemoryManager
from nova_core.types import KnowledgeFact


class KnowledgeEngine:
    def __init__(self, memory: MemoryManager):
        self.memory = memory

    def lookup(self, terms: list[str], limit: int = 10) -> list[KnowledgeFact]:
        return self.memory.query_facts(terms, limit=limit)

    def infer_transitive_is_a(self, subject: str, max_depth: int = 3) -> list[tuple[KnowledgeFact, list[str]]]:
        """Follow 'is_a' chains (e.g., Whale -> mammal -> warm-blooded vertebrate animal)."""
        visited: set[str] = {subject.lower()}
        frontier = [(subject, [subject])]
        discovered: list[tuple[KnowledgeFact, list[str]]] = []

        for _ in range(max_depth):
            next_frontier: list[tuple[str, list[str]]] = []
            for current, path in frontier:
                facts = self.memory.query_facts([current], limit=15)
                for f in facts:
                    if f.subject.lower() == current.lower():
                        discovered.append((f, path + [f"{f.predicate}:{f.obj}"]))
                        if f.predicate.lower() == "is_a" and f.obj.lower() not in visited:
                            visited.add(f.obj.lower())
                            next_frontier.append((f.obj, path + [f.obj]))
            frontier = next_frontier
            if not frontier:
                break
        return discovered

    def extract_triples_from_text(self, subject_hint: str, text: str) -> list[tuple[str, str, str]]:
        """Extract simple structured triples from encyclopedic lead sentences."""
        triples: list[tuple[str, str, str]] = []
        first_sentence = re.split(r"(?<=[.!?])\s+", text.strip())[0] if text.strip() else ""
        if not first_sentence:
            return triples

        # Pattern: "<Subject> is a/an <definition>."
        m = re.match(
            r"^([A-Z][A-Za-z0-9\-\s]{1,45}?)\s+(?:is|was)\s+(?:a|an|the)\s+([^\.;]{4,110})",
            first_sentence,
        )
        if m:
            subj = m.group(1).strip()
            obj = m.group(2).strip().rstrip(".,;")
            if subject_hint and subject_hint.lower() in subj.lower():
                subj = subject_hint
            triples.append((subj, "is_a", obj))

        # Pattern: "created by / founded by / invented by <Name>"
        m2 = re.search(r"\b(created by|founded by|invented by|developed by)\s+([A-Z][A-Za-z\.\-\s]{2,40}?)(?:,|\.|\bin\b|;|$)", text)
        if m2 and subject_hint:
            pred = m2.group(1).lower().replace(" ", "_")
            obj = m2.group(2).strip()
            triples.append((subject_hint, pred, obj))

        return triples[:3]
