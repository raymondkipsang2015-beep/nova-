-- NOVA AI PostgreSQL Migration Schema
-- Mirrors the SQLite schema in nova_core/memory/db.py for production scaling.

CREATE TABLE IF NOT EXISTS knowledge_triples (
    id SERIAL PRIMARY KEY,
    subject TEXT NOT NULL,
    predicate TEXT NOT NULL,
    object TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_url TEXT DEFAULT '',
    source_tier TEXT NOT NULL DEFAULT 'secondary',
    confidence REAL NOT NULL DEFAULT 0.5,
    status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NULL,
    access_count INTEGER NOT NULL DEFAULT 0
);

CREATE INDEX IF NOT EXISTS idx_knowledge_subject ON knowledge_triples (LOWER(subject));
CREATE INDEX IF NOT EXISTS idx_knowledge_status ON knowledge_triples (status);

CREATE TABLE IF NOT EXISTS research_cache (
    id SERIAL PRIMARY KEY,
    query_normalized TEXT NOT NULL UNIQUE,
    answer_summary TEXT NOT NULL,
    evidence_status TEXT NOT NULL,
    confidence REAL NOT NULL,
    sources_json JSONB NOT NULL,
    contradictions_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMPTZ NOT NULL,
    hit_count INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT 'New Session',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS conversation_messages (
    id SERIAL PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
    content TEXT NOT NULL,
    intent TEXT DEFAULT '',
    evidence_status TEXT DEFAULT '',
    trace_json JSONB DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS context_memory (
    conversation_id TEXT PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,
    active_entities_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    active_topic TEXT DEFAULT '',
    active_language TEXT DEFAULT '',
    last_intent TEXT DEFAULT '',
    variables_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS programming_memory (
    id SERIAL PRIMARY KEY,
    language TEXT NOT NULL,
    task_key TEXT NOT NULL,
    code_snippet TEXT NOT NULL,
    validation_status TEXT NOT NULL,
    notes TEXT DEFAULT '',
    usage_count INTEGER NOT NULL DEFAULT 1,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS reasoning_procedures (
    id SERIAL PRIMARY KEY,
    intent TEXT NOT NULL,
    problem_pattern TEXT NOT NULL,
    method TEXT NOT NULL,
    steps_json JSONB NOT NULL,
    success_count INTEGER NOT NULL DEFAULT 1,
    failure_count INTEGER NOT NULL DEFAULT 0,
    avg_latency_ms REAL NOT NULL DEFAULT 0.0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(intent, problem_pattern, method)
);

CREATE TABLE IF NOT EXISTS answer_evaluations (
    id SERIAL PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    query_text TEXT NOT NULL,
    intent TEXT NOT NULL,
    reasoning_level TEXT NOT NULL,
    evidence_status TEXT NOT NULL,
    initial_confidence REAL NOT NULL,
    final_confidence REAL NOT NULL,
    reflection_passed BOOLEAN NOT NULL,
    issues_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    user_verdict TEXT DEFAULT 'unrated',
    correction_text TEXT DEFAULT '',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS mistake_patterns (
    id SERIAL PRIMARY KEY,
    pattern_key TEXT NOT NULL UNIQUE,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    remediation_rule TEXT NOT NULL,
    occurrences INTEGER NOT NULL DEFAULT 1,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

