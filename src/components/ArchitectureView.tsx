import { useEffect, useState } from 'react';
import { novaApi } from '../api';

export function ArchitectureView() {
  const [docTab, setDocTab] = useState<'reasoning' | 'architecture'>('reasoning');
  const [archMarkdown, setArchMarkdown] = useState<string>('');
  const [reasoningMarkdown, setReasoningMarkdown] = useState<string>('');
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([novaApi.getArchitectureDoc(), novaApi.getReasoningDoc()])
      .then(([arch, reason]) => {
        setArchMarkdown(arch.markdown);
        setReasoningMarkdown(reason.markdown);
      })
      .catch((err) => setError((err as Error).message));
  }, []);

  const activeContent = docTab === 'reasoning' ? reasoningMarkdown : archMarkdown;

  return (
    <section className="bg-white border border-slate-200 rounded-xl p-8 max-w-4xl space-y-6">
      <div className="border-b border-slate-200 pb-4 flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">System Documentation</h2>
          <p className="text-xs text-slate-500 mt-1">
            Live specifications loaded from <span className="font-mono">docs/</span>.
          </p>
        </div>

        <div className="flex items-center gap-1 p-1 bg-slate-100 rounded-lg">
          <button
            type="button"
            onClick={() => setDocTab('reasoning')}
            className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
              docTab === 'reasoning' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Reasoning Engine Spec
          </button>
          <button
            type="button"
            onClick={() => setDocTab('architecture')}
            className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
              docTab === 'architecture' ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
            }`}
          >
            Phase 1 Architecture
          </button>
        </div>
      </div>

      {error && <div className="text-sm text-red-700">{error}</div>}

      {!activeContent && !error ? (
        <div className="text-sm text-slate-500">Loading specification...</div>
      ) : (
        <pre className="whitespace-pre-wrap font-sans text-sm text-slate-700 leading-relaxed">{activeContent}</pre>
      )}
    </section>
  );
}
