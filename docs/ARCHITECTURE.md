# NOVA AI — Architectural Analysis, Design & Phase 1 Blueprint

## 1. Feasibility Analysis

Building **NOVA AI** without pretrained neural language models is **technically feasible** when scoped accurately as an **independent computational intelligence system** rather than an open-ended creative text generator.

- **High Feasibility Areas**:
  - **Deterministic Query Parsing & Intent Routing**: Tokenization, POS-like heuristic tagging, entity/number extraction, and multi-clause task decomposition work reliably with rule-based parsers and pattern grammars.
  - **Mathematical & Symbolic Reasoning**: Safe AST math evaluation, algebraic/statistical computation, propositional forward chaining, transitive inheritance over knowledge graphs, and contradiction detection are *more reliable* than neural LLMs because they are exact and auditable.
  - **Structured Knowledge & Memory**: A relational triple store (SQLite -> PostgreSQL) with provenance, timestamps, confidence weights, TTL expiration, and usage reinforcement provides deterministic recall without hallucination.
  - **Independent Multi-Source Research**: Querying Wikipedia REST/Action APIs, SearXNG, Google CSE, and public web documents with HTML parsing, source-tier ranking, overlap comparison, and contradiction detection is fully achievable in pure software.
  - **Rule-Based & Template Code Intelligence**: Syntax validation (via Python `ast`, `node --check`, `gcc`/`g++`, SQLite in-memory SQL execution), algorithmic template synthesis, and unit-test verification are deterministic and transparent.

- **Low Feasibility / Explicitly Constrained Areas**:
  - Open-ended creative prose, nuanced literary style transfer, deep pragmatic sarcasm/idiom understanding, and arbitrary unscripted code synthesis across novel frameworks cannot match billion-parameter transformer models. NOVA handles this honestly by reporting confidence, evidence status, and scope boundaries rather than fabricating answers.

---

## 2. Pretrained Neural Language Model vs. NOVA Independent Computational Intelligence

| Dimension | Pretrained Neural Language Model (LLM) | NOVA Computational Intelligence |
| :--- | :--- | :--- |
| **Core Mechanism** | Next-token probability distribution across billions of learned weights | Explicit pipeline: Query Parser -> Symbolic/Math Reasoner -> Knowledge Graph -> Multi-Source Verifier -> Grammar NLG |
| **Knowledge Storage** | Implicit, compressed, lossy inside neural parameters; static cutoff | Explicit structured triples & documents in SQLite/PostgreSQL with source URL, timestamp, TTL, and confidence |
| **Reasoning** | Statistical pattern approximation (can hallucinate arithmetic or logic) | Exact AST mathematical computation, forward-chaining inference, and explicit conflict detection |
| **Truth & Uncertainty** | Confident-sounding fluent prose even when wrong ("hallucination") | Mandatory evidence status (`VERIFIED`, `CORROBORATED`, `SINGLE_SOURCE`, `CONFLICTING`, `INSUFFICIENT_EVIDENCE`) |
| **Learning / Updates** | Requires expensive fine-tuning or external RAG hacks | Immediate incremental insertion, superseding outdated triples, and usage-weighted retrieval |
| **Auditability** | Black-box activations | Full glass-box trace of entities, sub-tasks, inference rules, sources, and memory mutations |
| **Language Fluency** | High generality across arbitrary topics and styles | Structured, grammatical, domain-template NLG; lower stylistic variety |

---

## 3. Internal Architecture

```
User / OpenAI Client (POST /v1/chat/completions, model="nova-1")
        │
        ▼
┌─────────────────────────────────────────────────────────────┐
│  1. Query Understanding Engine (nova_core/query)            │
│     • Normalization, keyword/entity/date/number extraction  │
│     • Intent classification & multi-task decomposition      │
│     • Context reference resolution (pronouns, active topic) │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  2. Core Orchestrator & Planner (nova_core/engine.py)       │
│     • Checks fresh Knowledge & Research Cache               │
│     • Routes sub-tasks to specialized internal engines      │
└───────┬───────────────────┬──────────────────┬──────────────┘
        ▼                   ▼                  ▼
┌───────────────┐  ┌──────────────────┐  ┌───────────────────┐
│ 3A. Reasoning │  │ 3B. Research     │  │ 3C. Coding Engine │
│   Engine      │  │   System         │  │                   │
│ • Safe AST    │  │ • Wikipedia API  │  │ • 8 languages     │
│   math engine │  │ • SearXNG / CSE  │  │ • Rule templates  │
│ • Symbolic    │  │ • HTML parser    │  │ • Syntax & sandbox│
│   chaining    │  │ • Cross-source   │  │   test runner     │
│ • Conflict    │  │   verification   │  │ • Honest limits   │
│   detector    │  │ • Offline mode   │  └───────────────────┘
└───────┬───────┘  └────────┬─────────┘            │
        │                   │                      │
        │          ┌────────▼─────────┐            │
        │          │ 3D. External     │            │
        │          │   Providers      │            │
        │          │ • Travelly API   │            │
        │          └────────┬─────────┘            │
        ▼                   ▼                      ▼
┌─────────────────────────────────────────────────────────────┐
│  4. Knowledge & Memory Engine (nova_core/knowledge, memory) │
│     • Knowledge Triples   • Conversation Memory             │
│     • Context Memory      • Programming Memory              │
│     • SQLite (Phase 1) ──► PostgreSQL Migration Ready       │
└───────────────────────────┬─────────────────────────────────┘
                            ▼
┌─────────────────────────────────────────────────────────────┐
│  5. Language Generation Engine (nova_core/language)         │
│     • Grammatical composition, discourse connectors         │
│     • Evidence-status phrasing & explicit uncertainty       │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. Honest Limitations Without Pretrained Models

1. **Syntactic Coverage**: Queries phrased with unusual idioms, heavy slang, or nested sarcasm may fall back to keyword retrieval rather than deep semantic parsing.
2. **Language Generation Variety**: Responses are clear, grammatical, and structured, but use deterministic sentence templates rather than varied literary prose.
3. **Code Synthesis Boundaries**: NOVA generates, validates, and tests well-defined algorithms, data structures, SQL queries, HTML/CSS layouts, and REST scaffolds across 8 languages, and **explicitly declines** requests requiring large multi-file architecture invention outside its rule library.
4. **Online Dependency for Novel Facts**: When offline, NOVA relies strictly on its verified local Knowledge Memory and explicitly reports which live-research actions are unavailable.
5. **External Service Credentials**: Travelly and Google Custom Search require valid API credentials in environment variables; unconfigured providers are reported transparently rather than mocked.
