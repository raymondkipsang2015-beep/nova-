# NOVA AI — Independent Thinking & Reasoning Engine Specification

NOVA's internal thinking architecture operates entirely on deterministic algorithms, symbolic inference, mathematical solvers, and auditable SQLite memory—without any pretrained neural models or external LLM APIs.

---

## 1. Nine-Stage Internal Thinking Workflow

Every query traverses an explicit dependency-tracked workflow managed by `nova_core/reasoning/planner.py`:

1. **QUESTION**: Validates raw input length (`max_input_chars = 8000`) and strips control characters.
2. **UNDERSTANDING**: Extracts entities, keywords, numbers, relationships, programming language, context references, and missing information (`nova_core/query/understanding.py`).
3. **TASK_DECOMPOSITION**: Splits compound queries into bounded sub-tasks (`ReasoningBudget.max_subtasks`) and checks `SelfImprovementEngine` for previously proven procedures.
4. **INFORMATION_RETRIEVAL**: Queries local Knowledge Memory and (when `allow_web_research=True` and online) Wikipedia, SearXNG, or Google CSE (`nova_core/research/retriever.py`).
5. **EVIDENCE_ANALYSIS**: Compares source independence, ranks source tiers (`official` > `academic` > `encyclopedic` > `web`), detects year/numeric contradictions, and identifies missing information gaps (`LogicalAnalyticalEngine.analyze_evidence`).
6. **LOGICAL_REASONING**: Executes domain reasoning—forward chaining, AST math/algebra/probability/optimization, hypothetical scenario modeling, or multi-candidate problem solving.
7. **SOLUTION_GENERATION**: Synthesizes grammatical explanation, derivation steps, scenario comparison tables, assumptions, and limitations (`nova_core/language/generator.py`).
8. **SELF_CHECKING**: Runs `1..3` reflective passes (`ReflectiveEngine.review`) to detect unsupported assertions, verify calculation residuals, enforce `CONFLICTING` status downgrades, preserve hypothetical-vs-fact boundaries, and block leaked untrusted directives.
9. **FINAL_ANSWER**: Persists evaluation metrics (`answer_evaluations`) and proven procedures (`reasoning_procedures`) into SQLite and returns the audited response.

---

## 2. Thinking Capabilities (`nova_core/reasoning/`)

| Capability | Module | Implemented Mechanisms |
| :--- | :--- | :--- |
| **Logical Reasoning** | `logic_engine.py` | Bounded forward chaining over universal rules (`All A are B`), negative exclusion rules (`No A are B`), propositional modus ponens (`If P then Q`), transitive knowledge graph inheritance, and explicit contradiction detection. |
| **Analytical Reasoning** | `logic_engine.py`, `understanding.py` | Sub-task decomposition, missing-information flagging, multi-source consensus vs. conflict analysis, and source-tier evaluation. |
| **Problem Solving** | `problem_solver.py` | Multi-candidate strategy generation, algorithmic complexity comparison, deterministic sandbox verification, and highest-scored selection. |
| **Reflective Reasoning** | `reflective.py` | Multi-pass draft audit checking unsupported confidence, calculation cross-verification flags, unresolved contradictions, and untrusted directive leakage. |
| **Hypothetical Reasoning** | `hypothetical.py` | Deterministic what-if models (compound growth, break-even economics, percentage sensitivity, free-fall and uniform kinematics) with explicit assumptions, limitations, and `HYPOTHETICAL_MODEL` status. |
| **Mathematical Reasoning** | `math_engine.py` | Safe AST evaluator, implicit multiplication, variable substitution, linear & quadratic equation solvers with root substitution checks, descriptive statistics, probability (classical, binomial PMF, Bayes' theorem), and 1D bounded optimization. |
| **Multi-Step Reasoning** | `planner.py`, `engine.py` | Explicit stage DAG tracking, per-stage compute cost (`ms`), step limits, and cycle/loop prevention via visited task signatures. |

---

## 3. Configurable Thinking Control Levels

| Level | Max Steps | Max Subtasks | Max Sources | Inference Depth | Web Research | Multi-Candidate | Reflective Passes | Time Cap |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **FAST** | 3 | 1 | 1 | 1 | Cache/Local only | No | 1 | 800 ms |
| **NORMAL** | 6 | 3 | 2 | 2 | Yes | No | 1 | 4000 ms |
| **DEEP** | 12 | 6 | 4 | 4 | Yes | Yes | 2 | 8000 ms |
| **EXPERT** | 20 | 8 | 6 | 6 | Yes | Yes | 3 | 12000 ms |

---

## 4. Deterministic Self-Improvement (`self_improvement.py`)

NOVA does **not** perform neural-network training or weight updates. Instead, it improves deterministically over time by:
1. **Logging Answer Evaluations**: Storing confidence, reflection pass/fail status, and issues in `answer_evaluations`.
2. **Caching Proven Procedures**: Saving normalized problem patterns (`<N>` abstraction) and verified solution methods in `reasoning_procedures` for faster future recognition.
3. **Applying Verified Corrections**: Recording user-verified corrections in `mistake_patterns` and updating `knowledge_triples` with authoritative records.

---

## 5. Security & Reliability Controls

- **Step, Time, and Loop Guards**: `WorkflowExecutionTracker` halts cyclic sub-tasks and oversized execution budgets (`ReasoningBudgetExceeded`).
- **Untrusted Website Isolation**: `sanitize_untrusted_web_text()` strips prompt-injection directives (`ignore previous instructions`, `system prompt:`, `you are now`, script tags) from external web snippets before analysis or storage.
- **No Fabricated Evidence**: Missing inputs or offline states return explicit `INSUFFICIENT_EVIDENCE` or `UNAVAILABLE_OFFLINE` statuses with `0.00` confidence.
