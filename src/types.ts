export type NovaMode = 'online' | 'offline';
export type ReasoningLevel = 'FAST' | 'NORMAL' | 'DEEP' | 'EXPERT';

export interface NovaStatus {
  model: string;
  mode: NovaMode;
  reasoning_level: ReasoningLevel;
  memory: {
    active_knowledge_triples: number;
    conversations: number;
    messages: number;
    programming_snippets: number;
    cached_research_entries: number;
    learned_procedures: number;
    answer_evaluations: number;
    mistake_patterns: number;
    backend: string;
    postgres_migration_ready: boolean;
  };
  providers: {
    wikipedia: { configured: boolean; active_when_online: boolean };
    searxng: { configured: boolean };
    google_cse: { configured: boolean };
    travelly: { configured: boolean };
  };
}

export interface SourceRecord {
  name: string;
  url: string;
  tier: string;
  snippet: string;
  published_or_fetched: string;
  quality_score: number;
}

export interface WorkflowStageRecord {
  step_id: number;
  stage: string;
  description: string;
  depends_on: number[];
  status: string;
  cost_ms: number;
  output_summary: string;
}

export interface ReflectionReport {
  passed: boolean;
  passes_run: number;
  issues_found: string[];
  corrections_applied: string[];
  adjusted_confidence: number;
  adjusted_evidence_status: string;
}

export interface NovaTrace {
  query_analysis?: {
    raw_query: string;
    normalized_query: string;
    resolved_query: string;
    intent: string;
    sub_tasks: string[];
    keywords: string[];
    entities: string[];
    numbers: number[];
    programming_language: string;
    relationships: Array<[string, string, string]>;
    missing_info?: string[];
    context_resolved: boolean;
    is_question: boolean;
  };
  workflow?: {
    reasoning_level: ReasoningLevel;
    steps_executed: number;
    total_cost_ms: number;
    loop_prevented: boolean;
    budget_capped: boolean;
    workflow: WorkflowStageRecord[];
  };
  reflection?: ReflectionReport;
  evaluation_id?: number;
  learned_procedure_match?: {
    method: string;
    success_count: number;
    avg_latency_ms: number;
  } | null;
  mode?: NovaMode;
  reasoning_level?: ReasoningLevel;
  latency_ms?: number;
  reasoning?: {
    solved: boolean;
    method: string;
    answer_value: string;
    steps: string[];
    evidence_status: string;
    confidence: number;
    contradictions: string[];
    cross_verified?: boolean;
    candidates_evaluated?: Array<Record<string, unknown>>;
    scenarios?: Array<Record<string, unknown>>;
    assumptions?: string[];
    limitations?: string[];
  };
  research?: {
    query: string;
    online_used: boolean;
    from_cache: boolean;
    evidence_status: string;
    confidence: number;
    summary: string;
    sources: SourceRecord[];
    contradictions: string[];
    extracted_triples: Array<[string, string, string]>;
    missing_information?: string[];
    injection_attempts_blocked?: number;
    unavailable_reason: string;
  };
  coding?: CodeValidationResult;
  travelly?: {
    available: boolean;
    reason?: string;
    message: string;
  };
  sub_tasks?: Array<Record<string, unknown>>;
}

export interface NovaQueryResponse {
  answer: string;
  conversation_id: string;
  model: string;
  intent: string;
  reasoning_level: ReasoningLevel;
  evidence_status: string;
  confidence: number;
  mode: NovaMode;
  latency_ms: number;
  trace: NovaTrace;
}

export interface KnowledgeTriple {
  id: number;
  subject: string;
  predicate: string;
  object: string;
  source_name: string;
  source_url: string;
  source_tier: string;
  confidence: number;
  status: string;
  created_at: string;
  updated_at: string;
  expires_at: string | null;
  access_count: number;
}

export interface ProgrammingSnippet {
  id: number;
  language: string;
  task_key: string;
  code_snippet: string;
  validation_status: string;
  notes: string;
  usage_count: number;
  updated_at: string;
}

export interface SelfImprovementSnapshot {
  procedures: Array<{
    id: number;
    intent: string;
    problem_pattern: string;
    method: string;
    steps: string[];
    success_count: number;
    failure_count: number;
    avg_latency_ms: number;
    updated_at: string;
  }>;
  evaluations: Array<{
    id: number;
    conversation_id: string;
    query_text: string;
    intent: string;
    reasoning_level: string;
    evidence_status: string;
    initial_confidence: number;
    final_confidence: number;
    reflection_passed: number;
    issues: string[];
    user_verdict: string;
    correction_text: string;
    created_at: string;
  }>;
  mistake_patterns: Array<{
    id: number;
    pattern_key: string;
    category: string;
    description: string;
    remediation_rule: string;
    occurrences: number;
    last_seen_at: string;
  }>;
  mechanism_note: string;
}

export interface MemorySnapshot {
  stats: NovaStatus['memory'];
  facts: KnowledgeTriple[];
  programming: ProgrammingSnippet[];
  history: Array<{
    id: number;
    role: 'user' | 'assistant' | 'system';
    content: string;
    intent: string;
    evidence_status: string;
    trace: NovaTrace;
    created_at: string;
  }>;
  context: {
    conversation_id: string;
    active_entities: string[];
    active_topic: string;
    active_language: string;
    last_intent: string;
    variables: Record<string, unknown>;
    updated_at: string;
  } | null;
  self_improvement?: SelfImprovementSnapshot;
}

export interface CodeValidationResult {
  supported: boolean;
  language: string;
  task_summary: string;
  code: string;
  explanation: string;
  validation_passed: boolean;
  validation_output: string;
  execution_output: string;
  limitations_note: string;
}

export interface TestSuiteResult {
  passed: boolean;
  tests_run: number;
  failures: number;
  errors: number;
  output: string;
}
