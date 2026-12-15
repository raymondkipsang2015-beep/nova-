"""Query Understanding Engine for NOVA AI.

Responsible for input sanitization, normalization, keyword/entity/number extraction,
missing-information detection, intent classification (including hypothetical,
problem-solving, math, logic, and correction feedback), decomposition, and
context resolution without external LLMs.
"""

from __future__ import annotations

import re
from typing import Any

from nova_core.types import Intent, QueryAnalysis

STOPWORDS = {
    "a", "an", "the", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "can", "of", "in", "on", "at", "to", "for",
    "with", "by", "from", "about", "as", "into", "like", "through", "after",
    "over", "between", "out", "against", "during", "without", "before",
    "under", "around", "among", "and", "or", "but", "if", "then", "else",
    "what", "which", "who", "whom", "whose", "where", "when", "why", "how",
    "please", "tell", "me", "explain", "describe", "give", "show", "find",
    "calculate", "compute", "solve", "write", "create", "build", "make",
}

LANGUAGE_ALIASES = {
    "python": "python",
    "py": "python",
    "javascript": "javascript",
    "js": "javascript",
    "node": "javascript",
    "html": "html",
    "css": "css",
    "java": "java",
    "c++": "cpp",
    "cpp": "cpp",
    "c": "c",
    "sql": "sql",
    "sqlite": "sql",
    "postgres": "sql",
    "postgresql": "sql",
}

CODING_VERBS = {
    "code", "program", "script", "function", "algorithm", "implement",
    "write", "generate", "debug", "fix", "syntax", "compile", "test",
    "sort", "binary search", "fibonacci", "factorial", "quicksort",
    "mergesort", "query", "select", "table", "api", "endpoint", "html",
    "css", "webpage", "class", "linked list", "palindrome", "prime",
}

TRAVEL_TERMS = {
    "travelly", "flight", "flights", "hotel", "hotels", "itinerary",
    "airline", "airport", "booking", "trip", "trips", "destination",
}

LOGIC_MARKERS = (
    "implies", "therefore", "all ", "every ", "no ", "some ", "contradict",
    "consistent", "true or false", "deduce", "infer", "is it true that",
    "is this claim true", "is that claim true", "can we conclude",
    "syllogism", "is true?", "statement a:", "simultaneously",
)

MATH_KEYWORDS = (
    "calculate", "compute", "evaluate", "solve", "sum", "average", "mean",
    "median", "mode", "range", "variance", "std", "standard deviation",
    "factorial", "prime", "gcd", "lcm", "sqrt", "square root", "percent",
    "%", "equation", "plus", "minus", "times", "divided by", "probability",
    "binomial", "bayes", "maximize", "minimize", "p(a)", "p(b)",
    "average speed", "remains", "remaining",
)

HYPOTHETICAL_MARKERS = (
    "what if", "what-if", "suppose ", "assuming ", "hypothetical", "scenario",
    "what would happen if", "what might happen if", "if it grows", "if it increases",
    "break-even", "breakeven",
)


class QueryUnderstandingEngine:
    """Deterministic linguistic analyzer and input validator."""

    def analyze(self, raw_query: str, context: dict[str, Any] | None = None, max_chars: int = 8000) -> QueryAnalysis:
        context = context or {}
        # Security input validation: strip control chars & enforce max length
        sanitized = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", raw_query)[:max_chars]
        cleaned = re.sub(r"\s+", " ", sanitized.strip())
        normalized = cleaned.lower()

        resolved_query, context_resolved = self._resolve_context(cleaned, context)
        resolved_norm = resolved_query.lower()

        numbers = self._extract_numbers(resolved_query)
        prog_lang = self._detect_programming_language(resolved_norm)
        entities = self._extract_entities(resolved_query)
        keywords = self._extract_keywords(resolved_norm)
        relationships = self._extract_relationships(resolved_query)
        sub_tasks = self._decompose_tasks(resolved_query)
        intent = self._classify_intent(resolved_query, resolved_norm, prog_lang, relationships, sub_tasks)
        missing_info = self._detect_missing_info(resolved_query, resolved_norm, intent, entities, numbers, context_resolved)

        is_question = resolved_query.endswith("?") or any(
            resolved_norm.startswith(w + " ")
            for w in ("what", "who", "where", "when", "why", "how", "is", "are", "can", "does", "do", "which")
        )

        return QueryAnalysis(
            raw_query=raw_query,
            normalized_query=normalized,
            resolved_query=resolved_query,
            intent=intent,
            sub_tasks=sub_tasks,
            keywords=keywords,
            entities=entities,
            numbers=numbers,
            programming_language=prog_lang,
            relationships=relationships,
            missing_info=missing_info,
            context_resolved=context_resolved,
            is_question=is_question,
        )

    def _resolve_context(self, query: str, context: dict[str, Any]) -> tuple[str, bool]:
        active_entities: list[str] = context.get("active_entities", [])
        active_topic: str = context.get("active_topic", "")
        active_lang: str = context.get("active_language", "")
        last_result = context.get("variables", {}).get("last_result")

        resolved = query
        changed = False

        primary_ref = active_entities[0] if active_entities else active_topic
        if primary_ref:
            pronoun_pattern = re.compile(r"\b(it|its|they|them|that topic|the same)\b", re.IGNORECASE)
            if pronoun_pattern.search(resolved):
                if not re.search(r"\bis it true\b|\bmake it\b|\bwhat if it\b", resolved, re.IGNORECASE):
                    resolved = pronoun_pattern.sub(primary_ref, resolved, count=1)
                    changed = True

        if last_result is not None and re.search(r"\b(previous result|last result|that number|that value)\b", resolved, re.IGNORECASE):
            resolved = re.sub(
                r"\b(previous result|last result|that number|that value)\b",
                str(last_result),
                resolved,
                flags=re.IGNORECASE,
            )
            changed = True

        if active_lang and re.search(r"\b(same language|that language)\b", resolved, re.IGNORECASE):
            resolved = re.sub(r"\b(same language|that language)\b", active_lang, resolved, flags=re.IGNORECASE)
            changed = True

        return resolved, changed

    def _extract_numbers(self, text: str) -> list[float]:
        normalized_nums = re.sub(r"(?<=\d),(?=\d{3}\b)", "", text)
        matches = re.findall(r"(?<![A-Za-z_])[-+]?\d+(?:\.\d+)?(?![A-Za-z_])", normalized_nums)
        out: list[float] = []
        for m in matches:
            try:
                out.append(float(m))
            except ValueError:
                pass
        return out

    def _detect_programming_language(self, norm: str) -> str:
        if "c++" in norm or re.search(r"\bcpp\b", norm):
            return "cpp"
        for token, canonical in LANGUAGE_ALIASES.items():
            if token in ("c++", "cpp"):
                continue
            if token == "c":
                if re.search(r"\bin c\b|\bc program\b|\bc code\b|\bc language\b|\busing c\b", norm):
                    return "c"
            elif re.search(rf"\b{re.escape(token)}\b", norm):
                return canonical
        return ""

    def _extract_entities(self, text: str) -> list[str]:
        entities: list[str] = []
        for q in re.findall(r'"([^"]+)"|\'([^\']+)\'', text):
            val = (q[0] or q[1]).strip()
            if val and val not in entities:
                entities.append(val)

        tokens = re.findall(r"\b[A-Z][A-Za-z0-9_+-]*(?:\s+[A-Z][A-Za-z0-9_+-]*)*\b", text)
        ignored_starts = {
            "What", "Who", "Where", "When", "Why", "How", "Explain", "Describe",
            "Calculate", "Compute", "Solve", "Write", "Create", "Build", "Show",
            "Tell", "Find", "Does", "Is", "Are", "Can", "If", "All", "No",
            "Remember", "Check", "Compare", "Verify", "Test", "Generate", "List",
            "Give", "Suppose", "Assuming", "Maximize", "Minimize", "Correction",
            "Evaluate",
        }
        for tok in tokens:
            if tok in ignored_starts:
                continue
            if tok not in entities:
                entities.append(tok)

        m = re.search(
            r"(?:what is|who is|what are|define|about|tell me about|research)\s+(?:the\s+|a\s+|an\s+)?([A-Za-z0-9_+\-\s]{2,50}?)(?:\?|$|,|;|\band\b)",
            text,
            re.IGNORECASE,
        )
        if m:
            cand = m.group(1).strip(" .?!")
            if cand and cand.lower() not in STOPWORDS and cand not in entities:
                entities.append(cand)

        m_of = re.search(
            r"\bof\s+(?:the\s+)?([A-Za-z0-9_+\-\s]{2,50}?)(?:\?|$|,|;)",
            text,
            re.IGNORECASE,
        )
        if m_of:
            cand_of = m_of.group(1).strip(" .?!")
            if cand_of and cand_of.lower() not in STOPWORDS and cand_of not in entities:
                entities.append(cand_of)

        return entities

    def _extract_keywords(self, norm: str) -> list[str]:
        raw_tokens = re.findall(r"[a-z0-9_+\-]+", norm)
        seen: set[str] = set()
        keywords: list[str] = []
        for tok in raw_tokens:
            if len(tok) <= 1 and tok not in ("c",):
                continue
            if tok in STOPWORDS or tok.isdigit():
                continue
            if tok not in seen:
                seen.add(tok)
                keywords.append(tok)
        return keywords

    def _extract_relationships(self, text: str) -> list[tuple[str, str, str]]:
        triples: list[tuple[str, str, str]] = []
        stripped = text.strip()
        # Strip teaching prefixes and optional outer quotation marks
        body = re.sub(
            r"^(?:remember(?:\s+that)?|learn(?:\s+that)?|(?:save|store|record)\s+(?:this\s+)?(?:[a-z]+\s+){0,4}?fact\s*:|fact\s*:|note\s+that)\s*",
            "",
            stripped,
            flags=re.IGNORECASE,
        ).strip()
        if (body.startswith('"') and body.endswith('"')) or (body.startswith("'") and body.endswith("'")):
            body = body[1:-1].strip()

        # Pattern 1: "X has a <attribute> of <value>" (e.g., "The NOVA test city has a population of 25,000.")
        m_attr = re.match(
            r"^([A-Za-z0-9_\-\s]{2,50}?)\s+has\s+(?:an|a)\s+([a-z0-9_\-\s]{2,30}?)\s+of\s+([^\.\n;?]+)\.?$",
            body,
            re.IGNORECASE,
        )
        if m_attr:
            subj = m_attr.group(1).strip()
            pred = m_attr.group(2).strip().lower().replace(" ", "_")
            obj = m_attr.group(3).strip().rstrip(".")
            if subj and pred and obj:
                triples.append((subj, pred, obj))
                return triples

        patterns = [
            r"^([A-Za-z0-9_\-\s]{2,45}?)\s+(is a|is an|is|are|has|uses|invented|created|causes|equals|belongs to|[a-z]+_[a-z_]+)\s+([^\?\.\n;]+)\.?$",
        ]
        for pat in patterns:
            m = re.match(pat, body, re.IGNORECASE)
            if m:
                subj = m.group(1).strip()
                pred = m.group(2).strip().lower().replace("is an", "is_a").replace("is a", "is_a").replace(" ", "_")
                obj = m.group(3).strip().rstrip(".")
                if subj and obj and not subj.lower().startswith(("what", "who", "where", "when", "why", "how")):
                    triples.append((subj, pred, obj))
                    break
        return triples

    def _decompose_tasks(self, text: str) -> list[str]:
        norm = text.lower()
        # Keep multi-sentence logical premises together as a single logical inference unit
        if re.search(r"\b(all|every|no|if|some|statement\s+[a-z])\b.+[\.;,]\s+.+\?", text, re.IGNORECASE):
            return [text.strip()]

        # Keep reflective verification / equation review single-task
        if re.search(r"\b(review|verify|check)\b.+=", norm):
            return [text.strip()]

        # Keep coupled word problems or setup+explanation single-task
        if re.search(r"\b(spend|spent|sells|sold|buys|bought|remains|remaining|travels|employees|students|remote|participat)\b", norm) and len(self._extract_numbers(text)) >= 2:
            return [text.strip()]

        # Keep single-fact teaching single-task
        if re.match(r"^(?:remember|learn|(?:save|store|record)\b.*\bfact\s*:|fact:|note that)\b", norm):
            return [text.strip()]

        parts = re.split(r";|\band then\b|\?\s+", text)
        tasks = [p.strip() for p in parts if p and p.strip()]
        # If second part is only an explanation meta-directive ("Explain your calculation."), keep whole prompt intact
        if len(tasks) == 2 and re.match(r"^(?:explain|show|justify)\s+(?:your|the)\b", tasks[1], re.IGNORECASE):
            return [text.strip()]

        if len(tasks) == 1:
            m = re.match(
                r"^(.+?)\s+and\s+((?:calculate|compute|write|explain|find|search|check|verify|solve|maximize|minimize|evaluate)\b.+)$",
                text,
                re.IGNORECASE,
            )
            if m:
                tail = m.group(2).strip()
                # Do not split if the second clause is anaphoric (e.g., "...explain how NOVA would investigate them")
                if not re.search(r"\b(them|it|those|these|that|your calculation|how .* investigate)\b", tail, re.IGNORECASE):
                    tasks = [m.group(1).strip(), tail]
        return tasks if tasks else [text.strip()]

    def _classify_intent(
        self,
        raw: str,
        norm: str,
        prog_lang: str,
        relationships: list[tuple[str, str, str]],
        sub_tasks: list[str],
    ) -> Intent:
        if re.match(r"^correction\s*:", norm):
            return Intent.CORRECTION_FEEDBACK

        if len(sub_tasks) > 1:
            return Intent.COMPLEX_MULTI_STEP

        if re.match(r"^(?:remember|learn|(?:save|store|record)\b.*\bfact\s*:|store fact|save fact|fact:|note that)\b", norm):
            return Intent.KNOWLEDGE_TEACH

        if re.search(r"\b(what do you remember|show memory|list memory|memory status|knowledge base|learning status|self-improvement)\b", norm):
            return Intent.MEMORY_QUERY

        if re.search(r"\b(who are you|what are you|how do you work|your architecture|your capabilities|what can you do|are you offline|offline mode)\b", norm):
            return Intent.SYSTEM_CAPABILITY

        if any(re.search(rf"\b{t}\b", norm) for t in TRAVEL_TERMS):
            return Intent.TRAVEL_QUERY

        # Hypothetical / what-if simulation
        if any(m in norm for m in HYPOTHETICAL_MARKERS):
            return Intent.HYPOTHETICAL_SIMULATION

        # Algorithmic problem solving & analytical root-cause investigation
        if re.search(
            r"\b(best algorithm|fastest algorithm|compare .* algorithm|choose .* algorithm|problem[- ]solving|possible causes|root cause|falling sales|investigate .* causes|causes and explain)\b",
            norm,
        ):
            return Intent.PROBLEM_SOLVING

        has_coding_verb = any(re.search(rf"\b{re.escape(v)}\b", norm) for v in CODING_VERBS)
        if prog_lang and (has_coding_verb or "function" in norm or "example" in norm or "snippet" in norm or "debug" in norm or "error" in norm):
            return Intent.CODE_REQUEST
        if any(k in norm for k in ("binary search", "quicksort", "mergesort", "fibonacci", "sql query", "html page", "css grid", "flexbox", "debug code", "syntax check")):
            return Intent.CODE_REQUEST

        # Logic before math if multi-sentence premises or universal rules exist
        if (
            any(m in norm for m in LOGIC_MARKERS)
            or re.match(r"^is\s+(?:a|an)\s+.+\s+(?:a|an)\s+.+\??$", norm)
            or re.search(r"\bif\s+.+,\s+.+\..*\?", norm)
        ):
            if not self._looks_like_math(norm):
                return Intent.LOGICAL_INFERENCE

        if self._looks_like_math(norm):
            return Intent.MATH_COMPUTE

        if relationships and not raw.strip().endswith("?"):
            return Intent.KNOWLEDGE_TEACH

        return Intent.FACTUAL_LOOKUP

    def _looks_like_math(self, norm: str) -> bool:
        norm_ops = re.sub(r"(?<=\d),(?=\d{3}\b)", "", norm).replace("×", "*").replace("÷", "/")
        stripped = re.sub(r"^(calculate|compute|evaluate|solve|what is|what's)\s*:?\s*", "", norm_ops).rstrip("? .").strip()
        if re.fullmatch(r"[\d\s\+\-\*/\^\(\)\.%,]+", stripped) and any(op in stripped for op in "+-*/^%"):
            return True
        if re.search(r"\d+(?:\.\d+)?(?:\s*[\+\-\*/\^]\s*\d+(?:\.\d+)?)+(?:\s*=\s*[-+]?\d+(?:\.\d+)?)?", norm_ops):
            return True
        for k in MATH_KEYWORDS:
            if k in ("%", "prime"):
                continue
            if re.search(rf"\b{re.escape(k)}\b", norm) or k in norm:
                return True
        if "prime" in norm and (re.search(r"\d", norm) or "prime number" in norm):
            return True
        if "%" in norm and re.search(r"\d", norm):
            return True
        if re.search(r"\bsolve\s*:?\s*.+=.+", norm):
            return True
        if re.search(r"\b(spend|spent|sells|sold|buys|bought|remains|remaining|travels?|speed)\b", norm) and len(self._extract_numbers(norm)) >= 2:
            return True
        return False

    def _detect_missing_info(
        self,
        resolved: str,
        norm: str,
        intent: Intent,
        entities: list[str],
        numbers: list[float],
        context_resolved: bool,
    ) -> list[str]:
        missing: list[str] = []
        if not context_resolved and re.search(r"\b(it|they|them|that value)\b", norm) and intent == Intent.FACTUAL_LOOKUP:
            missing.append("Unresolved pronoun reference without prior conversation context.")
        if intent == Intent.HYPOTHETICAL_SIMULATION and len(numbers) == 0:
            missing.append("No numeric baseline or parameter values provided for scenario simulation.")
        if intent == Intent.FACTUAL_LOOKUP and not entities and len(resolved.split()) <= 2:
            missing.append("Query is too underspecified to identify a clear subject.")
        return missing
