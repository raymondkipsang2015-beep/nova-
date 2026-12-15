"""Language Generation Engine for NOVA AI.

Synthesizes structured natural-language responses from reasoning derivations,
hypothetical simulations, multi-candidate evaluations, research reports, and code
artifacts—always distinguishing facts from predictions and reporting uncertainty.
"""

from __future__ import annotations

from nova_core.types import CodeResult, EvidenceStatus, KnowledgeFact, ReasoningResult, ResearchReport


class LanguageGenerationEngine:
    """Rule- and template-driven natural language composer."""

    def from_reasoning(self, query: str, result: ReasoningResult) -> str:
        lines: list[str] = []
        if result.solved:
            lines.append(result.answer_value)
        else:
            lines.append(f"I could not derive a verified answer for that request. {result.answer_value}")

        if result.steps:
            lines.append("")
            lines.append("Reasoning steps:")
            for idx, step in enumerate(result.steps[:6], start=1):
                lines.append(f"{idx}. {step}")

        if result.scenarios:
            lines.append("")
            lines.append("Simulated scenario comparison (hypothetical model output, not empirical fact):")
            for sc in result.scenarios[:5]:
                summary = ", ".join(f"{k}={v}" for k, v in sc.items())
                lines.append(f"- {summary}")

        if result.assumptions:
            lines.append("")
            lines.append("Model assumptions:")
            for a in result.assumptions[:4]:
                lines.append(f"- {a}")

        if result.limitations:
            lines.append("")
            lines.append("Limitations:")
            for lim in result.limitations[:4]:
                lines.append(f"- {lim}")

        lines.append("")
        lines.append(self._format_evidence_footer(result.evidence_status, result.confidence))
        return "\n".join(lines)

    def from_research_and_facts(
        self,
        query: str,
        report: ResearchReport | None,
        local_facts: list[KnowledgeFact],
        mode: str,
    ) -> str:
        sections: list[str] = []

        if report and report.summary:
            sections.append(report.summary)
            if report.contradictions:
                sections.append("")
                sections.append("Detected discrepancies across sources:")
                for c in report.contradictions[:4]:
                    sections.append(f"- {c}")
        elif local_facts:
            sections.append("From NOVA's local knowledge memory:")
            for f in local_facts[:5]:
                pred = f.predicate.replace("_", " ")
                sections.append(f"- {f.subject} {pred} {f.obj} (source: {f.source_name}, confidence {f.confidence:.2f}).")
        else:
            if mode == "offline":
                sections.append(
                    "NOVA is currently operating in offline mode, and no matching verified facts were found in local knowledge memory."
                )
                if report and report.unavailable_reason:
                    sections.append(f"Unavailable online capability: {report.unavailable_reason}")
            else:
                sections.append(
                    "I searched configured knowledge sources and local memory, but did not find sufficient verified evidence to answer reliably."
                )

        if report and report.missing_information:
            sections.append("")
            sections.append("Information gaps identified:")
            for gap in report.missing_information[:3]:
                sections.append(f"- {gap}")

        if report and report.sources:
            sections.append("")
            sections.append("Sources consulted:")
            for src in report.sources[:5]:
                sections.append(f"- {src.name} [{src.tier}] ({src.url})")

        status = report.evidence_status if report else (
            EvidenceStatus.CACHED_MEMORY if local_facts else EvidenceStatus.INSUFFICIENT_EVIDENCE
        )
        conf = report.confidence if report else (max((f.confidence for f in local_facts), default=0.0))
        sections.append("")
        sections.append(self._format_evidence_footer(status, conf))
        return "\n".join(sections)

    def from_code_result(self, res: CodeResult) -> str:
        lines: list[str] = []
        if not res.supported:
            lines.append(f"Transparency notice: {res.limitations_note}")
            return "\n".join(lines)

        lines.append(res.explanation)
        lines.append("")
        lines.append(f"```{res.language}")
        lines.append(res.code.rstrip())
        lines.append("```")
        lines.append("")
        status_label = "Passed" if res.validation_passed else "Failed / Partial"
        lines.append(f"Internal verification ({res.language}): {status_label} — {res.validation_output}")
        if res.execution_output:
            lines.append(f"Test run output: {res.execution_output}")
        if res.limitations_note:
            lines.append(f"Scope note: {res.limitations_note}")
        return "\n".join(lines)

    def _format_evidence_footer(self, status: EvidenceStatus, confidence: float) -> str:
        descriptions = {
            EvidenceStatus.VERIFIED_DETERMINISTIC: "Verified deterministically by internal computation",
            EvidenceStatus.CORROBORATED: "Corroborated across multiple independent records",
            EvidenceStatus.SINGLE_SOURCE: "Supported by a single source (treat as provisional)",
            EvidenceStatus.CONFLICTING: "Conflicting evidence detected across sources",
            EvidenceStatus.HYPOTHETICAL_MODEL: "Hypothetical model projection (not a verified empirical fact)",
            EvidenceStatus.CACHED_MEMORY: "Retrieved from fresh local knowledge memory",
            EvidenceStatus.UNAVAILABLE_OFFLINE: "Online verification unavailable in offline mode",
            EvidenceStatus.INSUFFICIENT_EVIDENCE: "Insufficient verified evidence available",
        }
        desc = descriptions.get(status, status.value)
        return f"Evidence status: {status.value} ({desc}; confidence {confidence:.2f})."
