import type {
  CodeValidationResult,
  MemorySnapshot,
  NovaMode,
  NovaQueryResponse,
  NovaStatus,
  ReasoningLevel,
  TestSuiteResult,
} from './types';

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers || {}) },
    ...init,
  });
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data?.error?.message || data?.error || `Request failed (${res.status})`);
  }
  return data as T;
}

export const novaApi = {
  getStatus: () => requestJson<NovaStatus>('/api/nova/status'),

  setMode: (mode: NovaMode) =>
    requestJson<NovaStatus>('/api/nova/mode', {
      method: 'POST',
      body: JSON.stringify({ mode }),
    }),

  setReasoningLevel: (reasoning_level: ReasoningLevel) =>
    requestJson<NovaStatus>('/api/nova/level', {
      method: 'POST',
      body: JSON.stringify({ reasoning_level }),
    }),

  query: (query: string, conversation_id: string, mode?: NovaMode, reasoning_level?: ReasoningLevel) =>
    requestJson<NovaQueryResponse>('/api/nova/query', {
      method: 'POST',
      body: JSON.stringify({ query, conversation_id, mode, reasoning_level }),
    }),

  getMemory: (conversation_id: string) =>
    requestJson<MemorySnapshot>(`/api/nova/memory?conversation_id=${encodeURIComponent(conversation_id)}`),

  addFact: (payload: {
    subject: string;
    predicate: string;
    object: string;
    source_name: string;
    source_url?: string;
    confidence: number;
  }) =>
    requestJson<{ id: number; contradictions: string[] }>('/api/nova/memory/facts', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  deleteFact: (id: number) =>
    requestJson<{ deleted: boolean }>(`/api/nova/memory/facts/${id}`, {
      method: 'DELETE',
    }),

  submitCorrection: (payload: {
    query_text: string;
    correction_text: string;
    subject?: string;
    predicate?: string;
    object?: string;
    evaluation_id?: number;
  }) =>
    requestJson<{ learned: boolean; mechanism: string }>('/api/nova/improvement/correct', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),

  validateCode: (language: string, code: string) =>
    requestJson<CodeValidationResult>('/api/nova/code/validate', {
      method: 'POST',
      body: JSON.stringify({ language, code }),
    }),

  runTests: () =>
    requestJson<TestSuiteResult>('/api/nova/tests/run', {
      method: 'POST',
    }),

  getArchitectureDoc: () => requestJson<{ markdown: string }>('/api/nova/docs/architecture'),

  getReasoningDoc: () => requestJson<{ markdown: string }>('/api/nova/docs/reasoning'),

  listOpenAIModels: () => requestJson<Record<string, unknown>>('/v1/models'),

  openAIChatCompletion: (prompt: string, conversation_id?: string, reasoning_level?: ReasoningLevel) =>
    requestJson<Record<string, unknown>>('/v1/chat/completions', {
      method: 'POST',
      body: JSON.stringify({
        model: 'nova-1',
        messages: [{ role: 'user', content: prompt }],
        conversation_id,
        reasoning_level,
      }),
    }),
};
