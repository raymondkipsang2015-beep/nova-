import { useState } from 'react';
import { Plus, Search, Trash2 } from 'lucide-react';
import type { MemorySnapshot } from '../types';

interface MemoryViewProps {
  snapshot: MemorySnapshot | null;
  isLoading: boolean;
  onRefresh: () => Promise<void>;
  onAddFact: (fact: {
    subject: string;
    predicate: string;
    object: string;
    source_name: string;
    source_url?: string;
    confidence: number;
  }) => Promise<{ contradictions: string[] }>;
  onDeleteFact: (id: number) => Promise<void>;
}

export function MemoryView({
  snapshot,
  isLoading,
  onRefresh,
  onAddFact,
  onDeleteFact,
}: MemoryViewProps) {
  const [tab, setTab] = useState<'knowledge' | 'improvement' | 'programming' | 'context'>('knowledge');
  const [search, setSearch] = useState('');
  const [showAddForm, setShowAddForm] = useState(false);

  const [subject, setSubject] = useState('');
  const [predicate, setPredicate] = useState('is_a');
  const [obj, setObj] = useState('');
  const [sourceName, setSourceName] = useState('Manual Verified Entry');
  const [confidence, setConfidence] = useState('0.85');
  const [conflictBanner, setConflictBanner] = useState<string[]>([]);

  const handleCreateFact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!subject.trim() || !predicate.trim() || !obj.trim()) return;
    const res = await onAddFact({
      subject: subject.trim(),
      predicate: predicate.trim(),
      object: obj.trim(),
      source_name: sourceName.trim() || 'Workbench Entry',
      confidence: Math.min(1, Math.max(0.1, Number(confidence) || 0.75)),
    });
    setConflictBanner(res.contradictions || []);
    setSubject('');
    setObj('');
    setShowAddForm(false);
  };

  const filteredFacts = (snapshot?.facts || []).filter((f) => {
    if (!search.trim()) return true;
    const q = search.toLowerCase();
    return (
      f.subject.toLowerCase().includes(q) ||
      f.predicate.toLowerCase().includes(q) ||
      f.object.toLowerCase().includes(q) ||
      f.source_name.toLowerCase().includes(q)
    );
  });

  const improvement = snapshot?.self_improvement;

  return (
    <div className="space-y-6">
      {/* Top KPI Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="text-xs text-slate-500">Active Knowledge Triples</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1 tabular-nums">
            {snapshot?.stats.active_knowledge_triples ?? 0}
          </div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="text-xs text-slate-500">Learned Procedures</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1 tabular-nums">
            {snapshot?.stats.learned_procedures ?? 0}
          </div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="text-xs text-slate-500">Logged Evaluations</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1 tabular-nums">
            {snapshot?.stats.answer_evaluations ?? 0}
          </div>
        </div>
        <div className="bg-white border border-slate-200 rounded-xl p-4">
          <div className="text-xs text-slate-500">Mistake Patterns</div>
          <div className="text-2xl font-semibold text-slate-900 mt-1 tabular-nums">
            {snapshot?.stats.mistake_patterns ?? 0}
          </div>
        </div>
      </div>

      {conflictBanner.length > 0 && (
        <div className="bg-red-50 border border-red-200 rounded-xl p-4 text-sm text-red-800 space-y-1">
          <div className="font-semibold">Contradiction detected during fact insertion</div>
          {conflictBanner.map((c, idx) => (
            <div key={idx}>{c}</div>
          ))}
        </div>
      )}

      {/* Main Memory Table Surface */}
      <section className="bg-white border border-slate-200 rounded-xl">
        <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-1 p-1 bg-slate-100 rounded-lg">
            {(
              [
                ['knowledge', 'Knowledge Triples'],
                ['improvement', 'Self-Improvement'],
                ['programming', 'Programming Memory'],
                ['context', 'Context State'],
              ] as const
            ).map(([key, label]) => (
              <button
                key={key}
                type="button"
                onClick={() => setTab(key)}
                className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                  tab === key ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          <div className="flex items-center gap-3">
            {tab === 'knowledge' && (
              <>
                <div className="relative">
                  <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                  <input
                    type="text"
                    value={search}
                    onChange={(e) => setSearch(e.target.value)}
                    placeholder="Filter triples..."
                    aria-label="Filter knowledge triples"
                    className="pl-9 pr-3 py-1.5 text-xs border border-slate-200 rounded-lg bg-slate-50 text-slate-900 focus:outline-none focus:ring-2 focus:ring-blue-700"
                  />
                </div>
                <button
                  type="button"
                  onClick={() => setShowAddForm((v) => !v)}
                  className="px-3 py-1.5 text-xs font-medium text-white bg-blue-700 hover:bg-blue-800 rounded-lg flex items-center gap-1.5 whitespace-nowrap shrink-0"
                >
                  <Plus className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Add Fact</span>
                </button>
              </>
            )}
            <button
              type="button"
              onClick={onRefresh}
              disabled={isLoading}
              className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg whitespace-nowrap shrink-0"
            >
              Refresh
            </button>
          </div>
        </div>

        {showAddForm && tab === 'knowledge' && (
          <form onSubmit={handleCreateFact} className="p-6 border-b border-slate-200 bg-slate-50 grid grid-cols-1 md:grid-cols-6 gap-3 items-end">
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Subject</label>
              <input
                type="text"
                required
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="e.g. Helium"
                className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Predicate</label>
              <input
                type="text"
                required
                value={predicate}
                onChange={(e) => setPredicate(e.target.value)}
                placeholder="is_a"
                className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg font-mono"
              />
            </div>
            <div className="md:col-span-2">
              <label className="block text-xs font-medium text-slate-700 mb-1">Object</label>
              <input
                type="text"
                required
                value={obj}
                onChange={(e) => setObj(e.target.value)}
                placeholder="e.g. noble gas with atomic number 2"
                className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-700 mb-1">Confidence (0–1)</label>
              <input
                type="number"
                step="0.05"
                min="0.1"
                max="1.0"
                value={confidence}
                onChange={(e) => setConfidence(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg font-mono tabular-nums"
              />
            </div>
            <div className="flex gap-2">
              <button
                type="submit"
                className="px-4 py-2 text-xs font-medium text-white bg-blue-700 hover:bg-blue-800 rounded-lg whitespace-nowrap shrink-0"
              >
                Save Triple
              </button>
            </div>
            <div className="md:col-span-6">
              <label className="block text-xs font-medium text-slate-700 mb-1">Source Attribution</label>
              <input
                type="text"
                value={sourceName}
                onChange={(e) => setSourceName(e.target.value)}
                className="w-full px-3 py-2 text-xs bg-white border border-slate-200 rounded-lg"
              />
            </div>
          </form>
        )}

        {tab === 'knowledge' && (
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-slate-200 text-xs font-medium text-slate-500 bg-slate-50">
                  <th className="py-2.5 px-4">Subject</th>
                  <th className="py-2.5 px-4">Predicate</th>
                  <th className="py-2.5 px-4">Object</th>
                  <th className="py-2.5 px-4">Source &amp; Tier</th>
                  <th className="py-2.5 px-4 text-right">Confidence</th>
                  <th className="py-2.5 px-4 text-right">Hits</th>
                  <th className="py-2.5 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 text-xs">
                {filteredFacts.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-50">
                    <td className="py-2.5 px-4 font-medium text-slate-900">{f.subject}</td>
                    <td className="py-2.5 px-4 font-mono text-slate-600">{f.predicate}</td>
                    <td className="py-2.5 px-4 text-slate-700 max-w-md">{f.object}</td>
                    <td className="py-2.5 px-4 text-slate-600">
                      <span>{f.source_name}</span>
                      <span className="text-slate-400"> · {f.source_tier} · {f.status}</span>
                    </td>
                    <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-900">
                      {f.confidence.toFixed(2)}
                    </td>
                    <td className="py-2.5 px-4 text-right font-mono tabular-nums text-slate-600">
                      {f.access_count}
                    </td>
                    <td className="py-2.5 px-4 text-right">
                      <button
                        type="button"
                        onClick={() => onDeleteFact(f.id)}
                        aria-label={`Delete fact ${f.subject}`}
                        className="p-1 text-slate-400 hover:text-red-700 transition-colors"
                      >
                        <Trash2 className="w-3.5 h-3.5" aria-hidden="true" />
                      </button>
                    </td>
                  </tr>
                ))}
                {filteredFacts.length === 0 && (
                  <tr>
                    <td colSpan={7} className="py-8 text-center text-xs text-slate-500">
                      No matching knowledge triples found.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        )}

        {tab === 'improvement' && (
          <div className="p-6 space-y-6 text-xs">
            <div className="p-3 bg-slate-50 border border-slate-200 rounded-lg text-slate-700">
              {improvement?.mechanism_note ||
                'Deterministic symbolic procedure caching and rule refinement (no neural-network training).'}
            </div>

            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">Learned Problem-Solving Procedures</h3>
              {!improvement?.procedures.length ? (
                <p className="text-slate-500">Solve math, logic, or optimization queries to populate reusable procedures.</p>
              ) : (
                <div className="overflow-x-auto border border-slate-200 rounded-lg">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 text-slate-500">
                        <th className="py-2 px-3">Intent</th>
                        <th className="py-2 px-3">Pattern</th>
                        <th className="py-2 px-3">Method</th>
                        <th className="py-2 px-3 text-right">Successes</th>
                        <th className="py-2 px-3 text-right">Avg Latency</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                      {improvement.procedures.map((p) => (
                        <tr key={p.id}>
                          <td className="py-2 px-3 font-mono text-slate-900">{p.intent}</td>
                          <td className="py-2 px-3 font-mono text-slate-600">{p.problem_pattern}</td>
                          <td className="py-2 px-3 font-mono text-slate-700">{p.method}</td>
                          <td className="py-2 px-3 text-right font-mono tabular-nums">{p.success_count}</td>
                          <td className="py-2 px-3 text-right font-mono tabular-nums">{p.avg_latency_ms.toFixed(1)} ms</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">Recent Answer Evaluations &amp; Self-Checks</h3>
              {!improvement?.evaluations.length ? (
                <p className="text-slate-500">No evaluations logged yet.</p>
              ) : (
                <div className="overflow-x-auto border border-slate-200 rounded-lg">
                  <table className="w-full text-left border-collapse">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50 text-slate-500">
                        <th className="py-2 px-3">Query</th>
                        <th className="py-2 px-3">Level</th>
                        <th className="py-2 px-3">Status</th>
                        <th className="py-2 px-3 text-right">Conf</th>
                        <th className="py-2 px-3">Reflection</th>
                        <th className="py-2 px-3">Verdict</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-200">
                      {improvement.evaluations.slice(0, 12).map((ev) => (
                        <tr key={ev.id}>
                          <td className="py-2 px-3 text-slate-900 max-w-xs truncate">{ev.query_text}</td>
                          <td className="py-2 px-3 font-mono">{ev.reasoning_level}</td>
                          <td className="py-2 px-3 font-mono">{ev.evidence_status}</td>
                          <td className="py-2 px-3 text-right font-mono tabular-nums">{ev.final_confidence.toFixed(2)}</td>
                          <td className="py-2 px-3">{ev.reflection_passed ? 'passed' : 'revised'}</td>
                          <td className="py-2 px-3 font-mono">{ev.user_verdict}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="space-y-2">
              <h3 className="text-sm font-semibold text-slate-900">Tracked Mistake Patterns &amp; Remediation Rules</h3>
              {!improvement?.mistake_patterns.length ? (
                <p className="text-slate-500">No mistake patterns logged yet.</p>
              ) : (
                <div className="space-y-2">
                  {improvement.mistake_patterns.map((m) => (
                    <div key={m.id} className="p-3 border border-slate-200 rounded-lg space-y-1">
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold text-slate-900">{m.category} · {m.pattern_key}</span>
                        <span className="font-mono tabular-nums text-slate-500">{m.occurrences}x</span>
                      </div>
                      <div className="text-slate-700">{m.description}</div>
                      <div className="text-slate-500">Rule: {m.remediation_rule}</div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {tab === 'programming' && (
          <div className="p-6 space-y-4">
            {(snapshot?.programming || []).length === 0 ? (
              <p className="text-sm text-slate-500">
                No verified code snippets stored yet. Request a code pattern in the Console to populate Programming Memory.
              </p>
            ) : (
              snapshot?.programming.map((item) => (
                <div key={item.id} className="border border-slate-200 rounded-lg p-4 space-y-2">
                  <div className="flex items-center justify-between text-xs text-slate-600">
                    <span className="font-semibold text-slate-900 font-mono">
                      {item.language} · {item.task_key}
                    </span>
                    <span className="font-mono tabular-nums">
                      status: {item.validation_status} · reused {item.usage_count}x
                    </span>
                  </div>
                  <pre className="p-3 bg-slate-900 text-slate-100 rounded-md text-xs overflow-x-auto">
                    <code>{item.code_snippet}</code>
                  </pre>
                </div>
              ))
            )}
          </div>
        )}

        {tab === 'context' && (
          <div className="p-6 space-y-4 text-sm">
            {snapshot?.context ? (
              <dl className="grid grid-cols-1 md:grid-cols-[180px_1fr] gap-y-3 gap-x-4 text-xs">
                <dt className="text-slate-500 font-medium">Session ID</dt>
                <dd className="font-mono text-slate-900">{snapshot.context.conversation_id}</dd>
                <dt className="text-slate-500 font-medium">Active Entities</dt>
                <dd className="font-mono text-slate-900">
                  {snapshot.context.active_entities.join(', ') || 'None'}
                </dd>
                <dt className="text-slate-500 font-medium">Active Topic</dt>
                <dd className="text-slate-900">{snapshot.context.active_topic || 'None'}</dd>
                <dt className="text-slate-500 font-medium">Active Language</dt>
                <dd className="font-mono text-slate-900">{snapshot.context.active_language || 'None'}</dd>
                <dt className="text-slate-500 font-medium">Last Intent</dt>
                <dd className="font-mono text-slate-900">{snapshot.context.last_intent || 'None'}</dd>
                <dt className="text-slate-500 font-medium">Context Variables</dt>
                <dd className="font-mono text-slate-900">
                  {JSON.stringify(snapshot.context.variables)}
                </dd>
              </dl>
            ) : (
              <p className="text-slate-500">No active context memory yet.</p>
            )}
          </div>
        )}
      </section>
    </div>
  );
}
