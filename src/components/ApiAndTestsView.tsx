import { useState } from 'react';
import { CheckCircle2, Play, Terminal, XCircle } from 'lucide-react';
import { novaApi } from '../api';
import type { TestSuiteResult } from '../types';

export function ApiAndTestsView() {
  const [prompt, setPrompt] = useState('Calculate 15% of 240');
  const [apiResponse, setApiResponse] = useState<string>('');
  const [apiLoading, setApiLoading] = useState(false);

  const [testResult, setTestResult] = useState<TestSuiteResult | null>(null);
  const [testLoading, setTestLoading] = useState(false);

  const handleTestModels = async () => {
    setApiLoading(true);
    try {
      const data = await novaApi.listOpenAIModels();
      setApiResponse(JSON.stringify(data, null, 2));
    } catch (err) {
      setApiResponse(JSON.stringify({ error: (err as Error).message }, null, 2));
    } finally {
      setApiLoading(false);
    }
  };

  const handleTestCompletions = async (e: React.FormEvent) => {
    e.preventDefault();
    setApiLoading(true);
    try {
      const data = await novaApi.openAIChatCompletion(prompt);
      setApiResponse(JSON.stringify(data, null, 2));
    } catch (err) {
      setApiResponse(JSON.stringify({ error: (err as Error).message }, null, 2));
    } finally {
      setApiLoading(false);
    }
  };

  const handleRunTests = async () => {
    setTestLoading(true);
    try {
      const res = await novaApi.runTests();
      setTestResult(res);
    } catch (err) {
      setTestResult({
        passed: false,
        tests_run: 0,
        failures: 0,
        errors: 1,
        output: (err as Error).message,
      });
    } finally {
      setTestLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 items-start">
      {/* OpenAI-Compatible API Tester */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 space-y-5">
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">OpenAI-Compatible API (nova-1)</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Connect standard OpenAI SDK clients to <span className="font-mono">/v1/chat/completions</span> and{' '}
              <span className="font-mono">/v1/models</span>.
            </p>
          </div>
          <button
            type="button"
            onClick={handleTestModels}
            disabled={apiLoading}
            className="px-3 py-1.5 text-xs font-medium text-slate-700 bg-slate-100 hover:bg-slate-200 rounded-lg whitespace-nowrap shrink-0"
          >
            GET /v1/models
          </button>
        </div>

        <form onSubmit={handleTestCompletions} className="space-y-3">
          <label className="block text-xs font-medium text-slate-700">
            Test POST /v1/chat/completions (`model: "nova-1"`)
          </label>
          <div className="flex gap-2">
            <input
              type="text"
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              className="flex-1 px-3 py-2 text-xs bg-slate-50 border border-slate-200 rounded-lg text-slate-900"
            />
            <button
              type="submit"
              disabled={apiLoading}
              className="px-4 py-2 text-xs font-medium text-white bg-blue-700 hover:bg-blue-800 rounded-lg flex items-center gap-1.5 whitespace-nowrap shrink-0"
            >
              <Play className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Send Request</span>
            </button>
          </div>
        </form>

        <div className="space-y-2">
          <div className="text-xs font-medium text-slate-600">Response Payload</div>
          <pre className="p-4 bg-slate-900 text-slate-100 rounded-lg text-xs overflow-x-auto max-h-80">
            <code>{apiResponse || '// Click "GET /v1/models" or "Send Request" to inspect live JSON.'}</code>
          </pre>
        </div>
      </section>

      {/* Automated Unit Test Suite */}
      <section className="bg-white border border-slate-200 rounded-xl p-6 space-y-5">
        <div className="flex items-start justify-between gap-4 border-b border-slate-200 pb-4">
          <div>
            <h2 className="text-base font-semibold text-slate-900">Automated Verification Suite</h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Executes <span className="font-mono">python3 -m unittest</span> directly against <span className="font-mono">nova_core</span>.
            </p>
          </div>
          <button
            type="button"
            onClick={handleRunTests}
            disabled={testLoading}
            className="px-4 py-2 text-xs font-medium text-white bg-blue-700 hover:bg-blue-800 rounded-lg flex items-center gap-1.5 whitespace-nowrap shrink-0 disabled:opacity-50"
          >
            <Terminal className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{testLoading ? 'Running...' : 'Run Phase 1 Tests'}</span>
          </button>
        </div>

        {!testResult ? (
          <div className="py-10 text-center text-xs text-slate-500">
            Run the suite to verify Query Understanding, AST Math, Syllogisms, Memory Contradictions, Offline Guard, Coding Engine, and Travelly transparency.
          </div>
        ) : (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-4 text-xs">
              <div className="flex items-center gap-1.5 font-semibold">
                {testResult.passed ? (
                  <>
                    <CheckCircle2 className="w-4 h-4 text-emerald-700" aria-hidden="true" />
                    <span className="text-emerald-700">All Tests Passed</span>
                  </>
                ) : (
                  <>
                    <XCircle className="w-4 h-4 text-red-700" aria-hidden="true" />
                    <span className="text-red-700">Test Failures Detected</span>
                  </>
                )}
              </div>
              <span className="text-slate-500 font-mono tabular-nums">
                Ran {testResult.tests_run} · Failures {testResult.failures} · Errors {testResult.errors}
              </span>
            </div>

            <pre className="p-4 bg-slate-900 text-slate-100 rounded-lg text-xs overflow-x-auto max-h-80 whitespace-pre-wrap">
              <code>{testResult.output}</code>
            </pre>
          </div>
        )}
      </section>
    </div>
  );
}
