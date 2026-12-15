import { useState } from 'react';
import { ArrowUpRight, CheckCircle2, AlertTriangle, Info, Send, Sparkles, ShieldCheck } from 'lucide-react';
import type { NovaMode, NovaTrace, ReasoningLevel } from '../types';

export interface ChatTurn {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  queryText?: string;
  intent?: string;
  reasoning_level?: ReasoningLevel;
  evidence_status?: string;
  confidence?: number;
  latency_ms?: number;
  mode?: NovaMode;
  trace?: NovaTrace;
}

interface ConsoleViewProps {
  turns: ChatTurn[];
  selectedTurnId: string | null;
  onSelectTurn: (id: string) => void;
  onSendQuery: (query: string) => Promise<void>;
  onSubmitCorrection: (payload: {
    query_text: string;
    correction_text: string;
    evaluation_id?: number;
  }) => Promise<void>;
  isLoading: boolean;
  mode: NovaMode;
  reasoningLevel: ReasoningLevel;
  onChangeReasoningLevel: (level: ReasoningLevel) => Promise<void>;
}

const LEVELS: ReasoningLevel[] = ['FAST', 'NORMAL', 'DEEP', 'EXPERT'];

const PRESET_PROMPTS = [
  { label: 'Quadratic Math', query: 'Solve x^2 - 5x + 6 = 0' },
  { label: 'Bayes Prob', query: 'Compute Bayes probability for P(A)=0.01, P(B|A)=0.9, P(B)=0.05' },
  { label: '1D Optimize', query: 'Maximize x*(10 - x) for x from 0 to 10' },
  { label: 'What-If Model', query: 'What if 1000 grows at 8% for 10 years?' },
  { label: 'Forward Logic', query: 'All birds have feathers. All eagles are birds. Opus is an eagle. Does Opus have feathers?' },
  { label: 'Algorithm Eval', query: 'Compare and choose the best algorithm for searching a sorted list in Python' },
  { label: 'Web Research', query: 'What is Alan Turing known for?' },
];

function getStatusColorClass(status?: string): string {
  switch (status) {
    case 'VERIFIED_DETERMINISTIC':
    case 'CORROBORATED':
      return 'text-emerald-700';
    case 'SINGLE_SOURCE':
    case 'CACHED_MEMORY':
    case 'HYPOTHETICAL_MODEL':
      return 'text-amber-700';
    case 'CONFLICTING':
    case 'UNAVAILABLE_OFFLINE':
    case 'INSUFFICIENT_EVIDENCE':
      return 'text-red-700';
    default:
      return 'text-slate-600';
  }
}

export function ConsoleView({
  turns,
  selectedTurnId,
  onSelectTurn,
  onSendQuery,
  onSubmitCorrection,
  isLoading,
  mode,
  reasoningLevel,
  onChangeReasoningLevel,
}: ConsoleViewProps) {
  const [input, setInput] = useState('');
  const [correctionOpen, setCorrectionOpen] = useState(false);
  const [correctionText, setCorrectionText] = useState('');
  const [correctionSavedMsg, setCorrectionSavedMsg] = useState('');

  const selectedTurn =
    turns.find((t) => t.id === selectedTurnId && t.role === 'assistant') ||
    [...turns].reverse().find((t) => t.role === 'assistant') ||
    null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isLoading) return;
    setInput('');
    await onSendQuery(trimmed);
  };

  const handleSaveCorrection = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedTurn || !correctionText.trim()) return;
    const rawQ = selectedTurn.trace?.query_analysis?.raw_query || selectedTurn.queryText || 'Prior query';
    await onSubmitCorrection({
      query_text: rawQ,
      correction_text: correctionText.trim(),
      evaluation_id: selectedTurn.trace?.evaluation_id,
    });
    setCorrectionText('');
    setCorrectionOpen(false);
    setCorrectionSavedMsg('Verified correction logged in self-improvement memory.');
    setTimeout(() => setCorrectionSavedMsg(''), 4000);
  };

  return (
    <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_420px] gap-6 items-start">
      {/* Primary Conversation & Composer */}
      <section className="bg-white border border-slate-200 rounded-xl flex flex-col min-h-[660px]">
        <div className="px-6 py-4 border-b border-slate-200 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-slate-900">Computational Reasoning Console</h2>
              <p className="text-xs text-slate-500 mt-0.5">
                9-stage thinking workflow · {mode} mode · {reasoningLevel} reasoning depth
              </p>
            </div>

            {/* Thinking Control Level Selector */}
            <div className="flex items-center gap-2">
              <span className="text-xs font-medium text-slate-500 whitespace-nowrap">Thinking Depth</span>
              <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-lg" role="group" aria-label="Reasoning level">
                {LEVELS.map((lvl) => (
                  <button
                    key={lvl}
                    type="button"
                    disabled={isLoading}
                    onClick={() => onChangeReasoningLevel(lvl)}
                    className={`px-2.5 py-1 text-xs font-mono font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                      reasoningLevel === lvl ? 'bg-white text-blue-700 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    {lvl}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5">
            {PRESET_PROMPTS.map((p) => (
              <button
                key={p.label}
                type="button"
                disabled={isLoading}
                onClick={() => onSendQuery(p.query)}
                className="px-2.5 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-md transition-colors whitespace-nowrap shrink-0 disabled:opacity-50"
              >
                {p.label}
              </button>
            ))}
          </div>
        </div>

        {/* Message Stream */}
        <div className="flex-1 p-6 space-y-5 overflow-y-auto max-h-[540px]">
          {turns.length === 0 ? (
            <div className="py-12 text-center max-w-lg mx-auto space-y-3">
              <Sparkles className="w-6 h-6 text-blue-700 mx-auto" aria-hidden="true" />
              <h3 className="text-base font-semibold text-slate-900">Independent 9-stage reasoning ready</h3>
              <p className="text-sm text-slate-600 leading-relaxed">
                Test algebraic equations, probability &amp; optimization, hypothetical what-if simulations, multi-premise logic, or research verification across FAST, NORMAL, DEEP, and EXPERT budgets.
              </p>
            </div>
          ) : (
            turns.map((turn) => {
              const isUser = turn.role === 'user';
              const isSelected = selectedTurn?.id === turn.id;
              return (
                <div
                  key={turn.id}
                  onClick={() => !isUser && onSelectTurn(turn.id)}
                  className={`rounded-lg p-4 transition-colors ${
                    isUser
                      ? 'bg-slate-100 ml-8'
                      : isSelected
                      ? 'bg-white border border-blue-700 cursor-pointer'
                      : 'bg-white border border-slate-200 hover:border-slate-300 cursor-pointer'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                    <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                      <span className="font-semibold text-slate-800">{isUser ? 'User' : 'NOVA (nova-1)'}</span>
                      {turn.reasoning_level && (
                        <>
                          <span aria-hidden="true">·</span>
                          <span className="font-mono">{turn.reasoning_level}</span>
                        </>
                      )}
                      {turn.intent && (
                        <>
                          <span aria-hidden="true">·</span>
                          <span className="font-mono">{turn.intent}</span>
                        </>
                      )}
                      {turn.evidence_status && (
                        <>
                          <span aria-hidden="true">·</span>
                          <span className={`font-medium ${getStatusColorClass(turn.evidence_status)}`}>
                            {turn.evidence_status}
                          </span>
                        </>
                      )}
                    </div>
                    {typeof turn.latency_ms === 'number' && (
                      <div className="flex items-center gap-2 text-xs text-slate-500 font-mono tabular-nums">
                        <span>conf {(turn.confidence ?? 0).toFixed(2)}</span>
                        <span aria-hidden="true">·</span>
                        <span>{turn.latency_ms.toFixed(1)} ms</span>
                      </div>
                    )}
                  </div>
                  <div className="text-sm text-slate-800 whitespace-pre-wrap leading-relaxed">{turn.content}</div>
                </div>
              );
            })
          )}
          {isLoading && (
            <div className="rounded-lg p-4 border border-slate-200 bg-slate-50 text-sm text-slate-600">
              Executing NOVA {reasoningLevel} reasoning workflow...
            </div>
          )}
        </div>

        {/* Prompt Composer */}
        <form onSubmit={handleSubmit} className="p-4 border-t border-slate-200 flex items-center gap-3">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a math, logic, hypothetical what-if, problem-solving, or research query..."
            aria-label="Query input"
            className="flex-1 px-4 py-2.5 text-sm bg-slate-50 border border-slate-200 rounded-lg text-slate-900 placeholder:text-slate-400 focus:outline-none focus:ring-2 focus:ring-blue-700"
          />
          <button
            type="submit"
            disabled={isLoading || !input.trim()}
            className="px-4 py-2.5 text-sm font-medium text-white bg-blue-700 hover:bg-blue-800 rounded-lg transition-colors flex items-center gap-2 whitespace-nowrap shrink-0 disabled:opacity-50"
          >
            <Send className="w-4 h-4" aria-hidden="true" />
            <span>Run Query</span>
          </button>
        </form>
      </section>

      {/* Glass-Box Workflow & Reflective Trace Panel */}
      <aside className="bg-white border border-slate-200 rounded-xl p-5 space-y-5">
        <div className="border-b border-slate-200 pb-3 flex items-start justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold text-slate-900">Thinking Workflow &amp; Audit</h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Internal workflow stages, reflective checks, scenarios, and sources.
            </p>
          </div>
          {selectedTurn?.trace && (
            <button
              type="button"
              onClick={() => setCorrectionOpen((v) => !v)}
              className="px-2.5 py-1 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-md whitespace-nowrap shrink-0"
            >
              Submit Correction
            </button>
          )}
        </div>

        {correctionSavedMsg && (
          <div className="p-2.5 bg-emerald-50 border border-emerald-200 rounded-md text-xs text-emerald-800">
            {correctionSavedMsg}
          </div>
        )}

        {correctionOpen && selectedTurn?.trace && (
          <form onSubmit={handleSaveCorrection} className="p-3 bg-slate-50 border border-slate-200 rounded-lg space-y-2 text-xs">
            <label className="block font-medium text-slate-800">Verified Correction (Self-Improvement)</label>
            <textarea
              rows={2}
              required
              value={correctionText}
              onChange={(e) => setCorrectionText(e.target.value)}
              placeholder="State the verified correction or expected rule..."
              className="w-full px-2.5 py-1.5 bg-white border border-slate-200 rounded-md text-xs"
            />
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setCorrectionOpen(false)}
                className="px-2.5 py-1 text-slate-600 hover:text-slate-900"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-3 py-1 bg-blue-700 text-white rounded-md font-medium whitespace-nowrap"
              >
                Save Correction
              </button>
            </div>
          </form>
        )}

        {!selectedTurn?.trace ? (
          <div className="py-10 text-center text-xs text-slate-500">
            No trace selected yet. Submit a query or click a NOVA response.
          </div>
        ) : (
          <div className="space-y-5 text-xs">
            {/* 9-Stage Workflow Timeline */}
            {selectedTurn.trace.workflow && (
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-800">Internal Workflow Stages</span>
                  <span className="font-mono text-slate-500 tabular-nums">
                    {selectedTurn.trace.workflow.reasoning_level} · {selectedTurn.trace.workflow.steps_executed} steps
                  </span>
                </div>
                <ol className="space-y-1.5">
                  {selectedTurn.trace.workflow.workflow.map((st) => (
                    <li key={st.step_id} className="p-2 bg-slate-50 border border-slate-200 rounded-md space-y-0.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-mono font-semibold text-slate-900">
                          {st.step_id}. {st.stage}
                        </span>
                        <span className="font-mono text-slate-500 tabular-nums">{st.cost_ms.toFixed(1)} ms</span>
                      </div>
                      <div className="text-slate-600 leading-snug">{st.output_summary}</div>
                    </li>
                  ))}
                </ol>
              </div>
            )}

            {/* Reflective Self-Checking Report */}
            {selectedTurn.trace.reflection && (
              <div className="space-y-2 pt-4 border-t border-slate-200">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-800 flex items-center gap-1.5">
                    <ShieldCheck className="w-3.5 h-3.5 text-blue-700" aria-hidden="true" />
                    <span>Reflective Self-Check</span>
                  </span>
                  <span
                    className={`font-mono font-medium ${
                      selectedTurn.trace.reflection.passed ? 'text-emerald-700' : 'text-amber-700'
                    }`}
                  >
                    {selectedTurn.trace.reflection.passed ? 'PASSED' : 'REVISED'} · {selectedTurn.trace.reflection.passes_run} pass(es)
                  </span>
                </div>
                {selectedTurn.trace.reflection.issues_found.length > 0 && (
                  <ul className="list-disc list-inside text-amber-800 space-y-1">
                    {selectedTurn.trace.reflection.issues_found.map((iss, i) => (
                      <li key={i}>{iss}</li>
                    ))}
                  </ul>
                )}
                {selectedTurn.trace.reflection.corrections_applied.length > 0 && (
                  <ul className="list-disc list-inside text-slate-600 space-y-1">
                    {selectedTurn.trace.reflection.corrections_applied.map((corr, i) => (
                      <li key={i}>{corr}</li>
                    ))}
                  </ul>
                )}
              </div>
            )}

            {/* Hypothetical Scenarios or Candidate Evaluations */}
            {selectedTurn.trace.reasoning?.scenarios && selectedTurn.trace.reasoning.scenarios.length > 0 && (
              <div className="space-y-2 pt-4 border-t border-slate-200">
                <div className="font-semibold text-slate-800">Simulated Scenarios (Hypothetical)</div>
                <div className="space-y-1.5">
                  {selectedTurn.trace.reasoning.scenarios.map((sc, i) => (
                    <div key={i} className="p-2 bg-slate-50 border border-slate-200 rounded-md font-mono text-[11px] text-slate-800">
                      {Object.entries(sc)
                        .map(([k, v]) => `${k}: ${v}`)
                        .join(' · ')}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Research Sources & Injection Guard */}
            {selectedTurn.trace.research && (
              <div className="space-y-2 pt-4 border-t border-slate-200">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-800">Research &amp; Security</span>
                  <span className="font-mono text-slate-500">
                    blocked injections: {selectedTurn.trace.research.injection_attempts_blocked ?? 0}
                  </span>
                </div>

                {selectedTurn.trace.research.contradictions.length > 0 && (
                  <div className="p-2.5 bg-red-50 border border-red-200 rounded-md text-red-800 flex items-start gap-2">
                    <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" aria-hidden="true" />
                    <div>{selectedTurn.trace.research.contradictions.join(' ')}</div>
                  </div>
                )}

                {selectedTurn.trace.research.sources.map((src, i) => (
                  <div key={i} className="p-2 bg-slate-50 border border-slate-200 rounded-md space-y-1">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-slate-900 truncate">{src.name}</span>
                      <span className="font-mono text-slate-500 tabular-nums shrink-0">
                        {src.tier} · {src.quality_score.toFixed(2)}
                      </span>
                    </div>
                    {src.url.startsWith('http') && (
                      <a
                        href={src.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 text-blue-700 hover:underline truncate max-w-full"
                      >
                        <span className="truncate">{src.url}</span>
                        <ArrowUpRight className="w-3 h-3 shrink-0" aria-hidden="true" />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            )}

            {/* Coding Trace */}
            {selectedTurn.trace.coding && (
              <div className="space-y-2 pt-4 border-t border-slate-200">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-slate-800">Coding Verification</span>
                  <span className="font-mono text-slate-500">{selectedTurn.trace.coding.language}</span>
                </div>
                <div className="flex items-start gap-2 text-slate-700">
                  {selectedTurn.trace.coding.validation_passed ? (
                    <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0 mt-0.5" aria-hidden="true" />
                  ) : (
                    <Info className="w-4 h-4 text-amber-700 shrink-0 mt-0.5" aria-hidden="true" />
                  )}
                  <span>
                    {selectedTurn.trace.coding.validation_output || selectedTurn.trace.coding.limitations_note}
                  </span>
                </div>
              </div>
            )}
          </div>
        )}
      </aside>
    </div>
  );
}
