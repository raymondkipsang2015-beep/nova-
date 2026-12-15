"""Independent Multi-Source Research System for NOVA AI.

Retrieves factual material from Wikipedia API, optional SearXNG, optional Google CSE,
and public web pages—comparing sources, ranking source quality, detecting contradictions,
sanitizing untrusted website instructions, and enforcing ReasoningBudget limits.
"""

from __future__ import annotations

import json
import re
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from html.parser import HTMLParser
from typing import Any

from nova_core.config import NovaConfig
from nova_core.knowledge.graph import KnowledgeEngine
from nova_core.memory.manager import MemoryManager
from nova_core.types import EvidenceStatus, ReasoningBudget, ResearchReport, SourceRecord

INJECTION_LINE_PATTERNS = [
    re.compile(r"ignore\s+(?:all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"disregard\s+(?:all\s+)?prior\s+instructions", re.IGNORECASE),
    re.compile(r"\bsystem\s+prompt\s*:", re.IGNORECASE),
    re.compile(r"\byou\s+are\s+now\b", re.IGNORECASE),
    re.compile(r"\bassistant\s+instruction\s*:", re.IGNORECASE),
    re.compile(r"\bexecute\s+(?:shell|command|tool)\b", re.IGNORECASE),
]


class _PlainTextHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = False
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "noscript"):
            self._skip = False

    def handle_data(self, data: str) -> None:
        if not self._skip:
            stripped = data.strip()
            if stripped:
                self._chunks.append(stripped)

    def get_text(self) -> str:
        return " ".join(self._chunks)


def strip_html(raw_html: str) -> str:
    parser = _PlainTextHTMLParser()
    parser.feed(raw_html)
    return re.sub(r"\s+", " ", parser.get_text()).strip()


def sanitize_untrusted_web_text(text: str) -> tuple[str, int]:
    """Neutralize prompt-injection or instruction-like strings inside external website text."""
    blocked = 0
    clean_sentences: list[str] = []
    for seg in re.split(r"(?<=[.!?])\s+|\n+", text):
        if any(pat.search(seg) for pat in INJECTION_LINE_PATTERNS):
            blocked += 1
            continue
        clean_sentences.append(seg)
    return re.sub(r"\s+", " ", " ".join(clean_sentences)).strip(), blocked


def classify_source_tier(url: str) -> tuple[str, float]:
    lower = url.lower()
    if any(d in lower for d in (".gov", ".edu", "nist.gov", "nasa.gov", "ietf.org", "python.org", "postgresql.org", "sqlite.org")):
        return "official", 0.92
    if any(d in lower for d in ("arxiv.org", "stanford.edu", "mit.edu", "ncbi.nlm.nih.gov")):
        return "academic", 0.88
    if "wikipedia.org" in lower or "britannica.com" in lower:
        return "encyclopedic", 0.80
    return "web", 0.60


class IndependentResearchSystem:
    def __init__(self, config: NovaConfig, memory: MemoryManager, knowledge: KnowledgeEngine):
        self.config = config
        self.memory = memory
        self.knowledge = knowledge

    def research(
        self,
        query: str,
        entities: list[str],
        keywords: list[str],
        budget: ReasoningBudget | None = None,
        force_online: bool = False,
    ) -> ResearchReport:
        normalized = re.sub(r"\s+", " ", query.strip().lower())
        max_sources = budget.max_sources if budget else 3
        allow_web = budget.allow_web_research if budget else True

        # 1. Check fresh cached research first
        if not force_online:
            cached = self.memory.get_cached_research(normalized)
            if cached is not None:
                return cached

        # 2. Check local Knowledge Memory
        search_terms = entities if entities else keywords
        local_facts = self.knowledge.lookup(search_terms, limit=max_sources + 2)

        # 3. Respect offline mode OR FAST budget (no slow external web calls)
        if self.config.mode == "offline" or not allow_web:
            reason = (
                "Live web search is disabled in offline mode."
                if self.config.mode == "offline"
                else "External web fetching skipped in FAST reasoning mode (using local memory/cache only)."
            )
            if local_facts:
                summary_lines = [
                    f"{f.subject} {f.predicate.replace('_', ' ')} {f.obj}." for f in local_facts[:max_sources]
                ]
                sources = [
                    SourceRecord(
                        name=f.source_name,
                        url=f.source_url or "internal://knowledge_memory",
                        tier="internal_memory",
                        snippet=f"{f.subject} {f.predicate.replace('_', ' ')} {f.obj}",
                        published_or_fetched=f.updated_at,
                        quality_score=f.confidence,
                    )
                    for f in local_facts[:max_sources]
                ]
                return ResearchReport(
                    query=query,
                    online_used=False,
                    from_cache=False,
                    evidence_status=EvidenceStatus.CACHED_MEMORY,
                    confidence=max(f.confidence for f in local_facts[:max_sources]),
                    summary=" ".join(summary_lines),
                    sources=sources,
                    unavailable_reason=reason,
                )

            return ResearchReport(
                query=query,
                online_used=False,
                from_cache=False,
                evidence_status=EvidenceStatus.UNAVAILABLE_OFFLINE if self.config.mode == "offline" else EvidenceStatus.INSUFFICIENT_EVIDENCE,
                confidence=0.0,
                summary="",
                sources=[],
                missing_information=["No local knowledge record matched; online lookup did not run."],
                unavailable_reason=reason,
            )

        # 4. Online retrieval across configured independent providers
        sources: list[SourceRecord] = []
        blocked_injections = 0
        search_topic = entities[0] if entities else " ".join(keywords[:5]) or query

        wiki_sources, wiki_blocked = self._query_wikipedia(search_topic, limit=min(3, max_sources))
        sources.extend(wiki_sources)
        blocked_injections += wiki_blocked

        if self.config.searxng_base_url and len(sources) < max_sources:
            sx_sources, sx_blocked = self._query_searxng(search_topic, limit=max_sources - len(sources))
            sources.extend(sx_sources)
            blocked_injections += sx_blocked

        if self.config.google_cse_api_key and self.config.google_cse_cx and len(sources) < max_sources:
            gc_sources, gc_blocked = self._query_google_cse(search_topic, limit=max_sources - len(sources))
            sources.extend(gc_sources)
            blocked_injections += gc_blocked

        for f in local_facts[:2]:
            sources.append(
                SourceRecord(
                    name=f.source_name,
                    url=f.source_url or "internal://knowledge_memory",
                    tier="internal_memory",
                    snippet=f"{f.subject} {f.predicate.replace('_', ' ')} {f.obj}.",
                    published_or_fetched=f.updated_at,
                    quality_score=f.confidence,
                )
            )

        if not sources:
            return ResearchReport(
                query=query,
                online_used=True,
                from_cache=False,
                evidence_status=EvidenceStatus.INSUFFICIENT_EVIDENCE,
                confidence=0.0,
                summary="",
                sources=[],
                missing_information=["Configured online sources returned zero verifiable matches."],
                injection_attempts_blocked=blocked_injections,
                unavailable_reason="No configured online providers returned verifiable results.",
            )

        contradictions = self._detect_contradictions(sources)
        distinct_domains = {self._domain_of(s.url) for s in sources if s.url}
        if contradictions:
            status = EvidenceStatus.CONFLICTING
            confidence = max(0.35, max(s.quality_score for s in sources) - 0.25)
        elif len(distinct_domains) >= 2 or len(sources) >= 2:
            status = EvidenceStatus.CORROBORATED
            confidence = min(0.95, max(s.quality_score for s in sources) + 0.05)
        else:
            status = EvidenceStatus.SINGLE_SOURCE
            confidence = sources[0].quality_score

        sorted_sources = sorted(sources, key=lambda s: s.quality_score, reverse=True)[:max_sources]
        summary = self._synthesize_summary(sorted_sources)

        extracted_triples: list[tuple[str, str, str]] = []
        if status in (EvidenceStatus.CORROBORATED, EvidenceStatus.SINGLE_SOURCE) and sorted_sources:
            top = sorted_sources[0]
            if top.tier != "internal_memory":
                extracted_triples = self.knowledge.extract_triples_from_text(search_topic, top.snippet)
                for subj, pred, obj in extracted_triples:
                    _, mem_conflicts = self.memory.add_fact(
                        subject=subj,
                        predicate=pred,
                        obj=obj,
                        source_name=top.name,
                        source_url=top.url,
                        source_tier=top.tier,
                        confidence=min(confidence, 0.85),
                        ttl_hours=self.config.cache_ttl_hours,
                    )
                    contradictions.extend(mem_conflicts)

        report = ResearchReport(
            query=query,
            online_used=True,
            from_cache=False,
            evidence_status=status,
            confidence=confidence,
            summary=summary,
            sources=sorted_sources,
            contradictions=contradictions,
            extracted_triples=extracted_triples,
            injection_attempts_blocked=blocked_injections,
        )
        self.memory.save_research_cache(normalized, report)
        return report

    def _http_get_json(self, url: str) -> dict[str, Any] | list[Any] | None:
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": self.config.user_agent,
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=self.config.research_timeout_sec) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw)
        except Exception:
            return None

    def _query_wikipedia(self, topic: str, limit: int = 2) -> tuple[list[SourceRecord], int]:
        results: list[SourceRecord] = []
        blocked_total = 0
        now = datetime.now(timezone.utc).isoformat()

        search_qs = urllib.parse.urlencode(
            {
                "action": "query",
                "list": "search",
                "srsearch": topic,
                "srlimit": limit,
                "format": "json",
            }
        )
        search_data = self._http_get_json(f"https://en.wikipedia.org/w/api.php?{search_qs}")
        titles: list[str] = []
        if isinstance(search_data, dict):
            for item in search_data.get("query", {}).get("search", []):
                if item.get("title"):
                    titles.append(item["title"])

        if not titles:
            titles = [topic]

        for title in titles[:limit]:
            slug = urllib.parse.quote(title.replace(" ", "_"))
            summary_data = self._http_get_json(f"https://en.wikipedia.org/api/rest_v1/page/summary/{slug}")
            if isinstance(summary_data, dict) and summary_data.get("extract"):
                clean_extract, blocked = sanitize_untrusted_web_text(summary_data["extract"][:550])
                blocked_total += blocked
                page_url = (
                    summary_data.get("content_urls", {}).get("desktop", {}).get("page")
                    or f"https://en.wikipedia.org/wiki/{slug}"
                )
                results.append(
                    SourceRecord(
                        name=f"Wikipedia: {summary_data.get('title', title)}",
                        url=page_url,
                        tier="encyclopedic",
                        snippet=clean_extract,
                        published_or_fetched=now,
                        quality_score=0.80,
                    )
                )
        return results, blocked_total

    def _query_searxng(self, topic: str, limit: int = 3) -> tuple[list[SourceRecord], int]:
        base = self.config.searxng_base_url.rstrip("/")
        qs = urllib.parse.urlencode({"q": topic, "format": "json"})
        data = self._http_get_json(f"{base}/search?{qs}")
        results: list[SourceRecord] = []
        blocked_total = 0
        now = datetime.now(timezone.utc).isoformat()
        if isinstance(data, dict):
            for item in data.get("results", [])[:limit]:
                url = item.get("url", "")
                raw_snip = strip_html(item.get("content", "") or "")
                snippet, blocked = sanitize_untrusted_web_text(raw_snip[:450])
                blocked_total += blocked
                if url and snippet:
                    tier, score = classify_source_tier(url)
                    results.append(
                        SourceRecord(
                            name=item.get("title", url),
                            url=url,
                            tier=tier,
                            snippet=snippet,
                            published_or_fetched=now,
                            quality_score=score,
                        )
                    )
        return results, blocked_total

    def _query_google_cse(self, topic: str, limit: int = 3) -> tuple[list[SourceRecord], int]:
        qs = urllib.parse.urlencode(
            {
                "key": self.config.google_cse_api_key,
                "cx": self.config.google_cse_cx,
                "q": topic,
                "num": limit,
            }
        )
        data = self._http_get_json(f"https://www.googleapis.com/customsearch/v1?{qs}")
        results: list[SourceRecord] = []
        blocked_total = 0
        now = datetime.now(timezone.utc).isoformat()
        if isinstance(data, dict):
            for item in data.get("items", [])[:limit]:
                url = item.get("link", "")
                snippet, blocked = sanitize_untrusted_web_text((item.get("snippet", "") or "")[:450])
                blocked_total += blocked
                if url and snippet:
                    tier, score = classify_source_tier(url)
                    results.append(
                        SourceRecord(
                            name=item.get("title", url),
                            url=url,
                            tier=tier,
                            snippet=snippet,
                            published_or_fetched=now,
                            quality_score=score,
                        )
                    )
        return results, blocked_total

    def _detect_contradictions(self, sources: list[SourceRecord]) -> list[str]:
        contradictions: list[str] = []
        if len(sources) < 2:
            return contradictions

        year_sets: list[tuple[str, set[str]]] = []
        for s in sources:
            years = set(re.findall(r"\b(?:1[4-9]\d{2}|20[0-2]\d)\b", s.snippet))
            if years:
                year_sets.append((s.name, years))

        for i in range(len(year_sets)):
            for j in range(i + 1, len(year_sets)):
                n1, y1 = year_sets[i]
                n2, y2 = year_sets[j]
                if len(y1) == 1 and len(y2) == 1 and y1 != y2:
                    s1 = next((s.snippet.lower() for s in sources if s.name == n1), "")
                    s2 = next((s.snippet.lower() for s in sources if s.name == n2), "")
                    for cue in ("born", "founded", "released", "established", "discovered", "invented"):
                        if cue in s1 and cue in s2:
                            contradictions.append(
                                f"Year discrepancy for '{cue}': {n1} cites {next(iter(y1))} while {n2} cites {next(iter(y2))}."
                            )
        return contradictions

    def _synthesize_summary(self, sorted_sources: list[SourceRecord]) -> str:
        primary = sorted_sources[0]
        parts = [primary.snippet.strip()]
        if len(sorted_sources) > 1:
            secondary = sorted_sources[1]
            if secondary.snippet.strip() and secondary.snippet[:60] != primary.snippet[:60]:
                first_sec = re.split(r"(?<=[.!?])\s+", secondary.snippet.strip())[0]
                if first_sec and first_sec not in primary.snippet:
                    parts.append(f"Additionally ({secondary.name}): {first_sec}")
        return " ".join(parts)

    def _domain_of(self, url: str) -> str:
        try:
            return urllib.parse.urlparse(url).netloc or url
        except Exception:
            return url
