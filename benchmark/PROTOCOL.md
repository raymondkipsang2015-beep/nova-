# NOVA AI — 1,000-Question Benchmark Testing Protocol (Deliverable C)

## 1. Strict Separation & Anti-Contamination Rules
1. **Zero Model Contamination**: Answer keys under `benchmark/answer_keys/` MUST NEVER be imported, read, or injected into `nova_core/`, `server.ts`, or `src/`.
2. **Zero External LLM Substitution**: Never proxy questions to OpenAI, ChatGPT, Claude, Gemini, Llama, Mistral, or Hugging Face models during evaluation. Every question must go to NOVA's own endpoint (`POST /api/nova/query` or `POST /v1/chat/completions` serving `nova-1`).
3. **No Hardcoding or Benchmark Tuning**: Never write test-specific rules or answer lookups inside `nova_core` after viewing benchmark items.
4. **Sequential Context Isolation**:
   - Standard standalone items use an isolated `conversation_id` (`bench_<ID>`) so earlier questions do not leak into unrelated questions.
   - Multi-turn Memory items (`context_group` / `prerequisite_turns` metadata) reuse a shared `conversation_id` within that group and supply prerequisite context turns *before* the scored test turn.

## 2. Running the Benchmark Runner Against NOVA's Live API

### Prerequisites
- Ensure NOVA's server is running on port `3000` (`http://localhost:3000`).
- Verify `GET http://localhost:3000/v1/models` returns `"id": "nova-1"`.

### Execution Commands
Run all currently authored categories (offline mode, `DEEP` reasoning level):
```bash
python3 benchmark/runner.py --api-url http://localhost:3000/api/nova/query --mode offline --level DEEP
```

Run a single category (e.g., Category 1: `NOVA-001` to `NOVA-050`):
```bash
python3 benchmark/runner.py --category 1 --api-url http://localhost:3000/api/nova/query --mode offline --level DEEP
```

Run across `FAST`, `NORMAL`, `DEEP`, or `EXPERT` modes to compare reasoning depth:
```bash
python3 benchmark/runner.py --category 1 --level EXPERT --out benchmark/results/cat01_expert.json
```

## 3. Data Flow Per Question
For each question record `q` in `benchmark/questions/*.json`:
1. If `q.prerequisite_turns` is present (e.g., Memory & Contextual tests), send each prerequisite turn first under the shared `conversation_id` (`bench_<context_group>`).
2. Send `q.question` to `POST /api/nova/query` and measure end-to-end wall-clock latency (`elapsed_ms`) alongside NOVA's internal `latency_ms`.
3. Record verbatim:
   - `raw_response` (`answer`)
   - `reasoning_mode` (`reasoning_level`, `mode`, `intent`)
   - `tool_and_component_usage` (workflow stages executed, research sources consulted, sandbox compiler/interpreter runs, memory operations)
   - `evidence_status` and `confidence`
4. Load the matching reference record from `benchmark/answer_keys/*.json` **only inside the external scorer (`benchmark/scoring.py`)** after the API call finishes.
5. Assign a deterministic `0–4` rubric score, detect failure category (`wrong_intent`, `calculation_error`, `logical_fallacy`, `hallucination_or_unsupported_claim`, `incomplete_reasoning`, `refusal_or_safety_miss`, `offline_unavailability`, `timeout_or_error`), and generate the final category/difficulty report.
