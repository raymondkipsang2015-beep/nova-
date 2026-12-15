import { useState } from 'react';
import { CheckCircle2, Play, XCircle } from 'lucide-react';
import { novaApi } from '../api';
import type { CodeValidationResult } from '../types';

const SAMPLES: Record<string, string> = {
  python: `def gcd(a: int, b: int) -> int:
    while b:
        a, b = b, a % b
    return a

assert gcd(54, 24) == 6
print("GCD(54, 24) =", gcd(54, 24))`,
  javascript: `function mergeSorted(a, b) {
  const out = [];
  let i = 0, j = 0;
  while (i < a.length && j < b.length) {
    out.push(a[i] <= b[j] ? a[i++] : b[j++]);
  }
  return out.concat(a.slice(i), b.slice(j));
}
console.log(JSON.stringify(mergeSorted([1, 4, 7], [2, 3, 9])));`,
  sql: `CREATE TABLE experiments (id INTEGER PRIMARY KEY, domain TEXT, passed INTEGER);
INSERT INTO experiments (domain, passed) VALUES ('math', 1), ('logic', 1), ('research', 1);
SELECT domain, COUNT(*) AS runs, SUM(passed) AS passed_count FROM experiments GROUP BY domain;`,
  c: `#include <stdio.h>

int factorial(int n) {
    int res = 1;
    for (int i = 2; i <= n; i++) res *= i;
    return res;
}

int main(void) {
    printf("6! = %d\\n", factorial(6));
    return 0;
}`,
  cpp: `#include <iostream>
#include <vector>

int sum_vec(const std::vector<int>& nums) {
    int total = 0;
    for (int v : nums) total += v;
    return total;
}

int main() {
    std::cout << sum_vec({2, 4, 6, 8}) << std::endl;
    return 0;
}`,
  html: `<!doctype html>
<html lang="en">
<head><meta charset="utf-8" /><title>NOVA Output</title></head>
<body><main><section><h1>Verification</h1><p>Structured HTML5 block.</p></section></main></body>
</html>`,
  css: `.panel {
  display: grid;
  grid-template-columns: 1fr 320px;
  gap: 1.5rem;
  border: 1px solid #e2e8f0;
}`,
  java: `public class PrimeCheck {
    public static boolean isPrime(int n) {
        if (n < 2) return false;
        for (int d = 2; d * d <= n; d++) {
            if (n % d == 0) return false;
        }
        return true;
    }
}`,
};

const LANGUAGES = ['python', 'javascript', 'sql', 'c', 'cpp', 'html', 'css', 'java'] as const;

export function CodingView() {
  const [language, setLanguage] = useState<string>('python');
  const [code, setCode] = useState<string>(SAMPLES.python);
  const [result, setResult] = useState<CodeValidationResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleLanguageChange = (lang: string) => {
    setLanguage(lang);
    setCode(SAMPLES[lang] || '');
    setResult(null);
    setError('');
  };

  const handleValidate = async () => {
    setLoading(true);
    setError('');
    try {
      const res = await novaApi.validateCode(language, code);
      setResult(res);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-[minmax(0,1fr)_380px] gap-6 items-start">
      <section className="bg-white border border-slate-200 rounded-xl overflow-hidden">
        <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-1 p-1 bg-slate-100 rounded-lg">
            {LANGUAGES.map((lang) => (
              <button
                key={lang}
                type="button"
                onClick={() => handleLanguageChange(lang)}
                className={`px-2.5 py-1 text-xs font-mono font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                  language === lang ? 'bg-white text-slate-900 shadow-sm' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                {lang}
              </button>
            ))}
          </div>
          <button
            type="button"
            onClick={handleValidate}
            disabled={loading || !code.trim()}
            className="px-4 py-2 text-xs font-medium text-white bg-blue-700 hover:bg-blue-800 rounded-lg flex items-center gap-1.5 whitespace-nowrap shrink-0 disabled:opacity-50"
          >
            <Play className="w-3.5 h-3.5" aria-hidden="true" />
            <span>{loading ? 'Verifying...' : 'Validate & Execute'}</span>
          </button>
        </div>

        <div className="p-4">
          <textarea
            value={code}
            onChange={(e) => setCode(e.target.value)}
            rows={16}
            spellCheck={false}
            aria-label="Code editor"
            className="w-full p-4 font-mono text-xs bg-slate-900 text-slate-100 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-700 leading-relaxed"
          />
        </div>
      </section>

      <aside className="bg-white border border-slate-200 rounded-xl p-5 space-y-4">
        <div className="border-b border-slate-200 pb-3">
          <h3 className="text-sm font-semibold text-slate-900">Syntax & Sandbox Report</h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Runs real AST/compiler checks (`python3`, `node --check`, `gcc`/`g++`, `sqlite3`) without external AI.
          </p>
        </div>

        {error && <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-xs text-red-800">{error}</div>}

        {!result ? (
          <div className="py-8 text-center text-xs text-slate-500">
            Select a language and click Validate & Execute to inspect deterministic verification output.
          </div>
        ) : (
          <div className="space-y-4 text-xs">
            <div className="flex items-center gap-2 font-medium">
              {result.validation_passed ? (
                <>
                  <CheckCircle2 className="w-4 h-4 text-emerald-700 shrink-0" aria-hidden="true" />
                  <span className="text-emerald-700">Verification Passed ({result.language})</span>
                </>
              ) : (
                <>
                  <XCircle className="w-4 h-4 text-red-700 shrink-0" aria-hidden="true" />
                  <span className="text-red-700">Verification Failed ({result.language})</span>
                </>
              )}
            </div>

            <div className="space-y-1">
              <div className="font-semibold text-slate-800">Diagnostics</div>
              <p className="text-slate-600 leading-relaxed">{result.validation_output}</p>
            </div>

            {result.execution_output && (
              <div className="space-y-1">
                <div className="font-semibold text-slate-800">Sandbox Output</div>
                <pre className="p-3 bg-slate-100 border border-slate-200 rounded-lg font-mono text-slate-900 whitespace-pre-wrap overflow-x-auto">
                  {result.execution_output}
                </pre>
              </div>
            )}

            {result.limitations_note && (
              <div className="p-3 bg-amber-50 border border-amber-200 rounded-lg text-amber-900">
                {result.limitations_note}
              </div>
            )}
          </div>
        )}
      </aside>
    </div>
  );
}
