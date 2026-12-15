"""SQLite storage layer with PostgreSQL migration parity for NOVA AI."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SEED_KNOWLEDGE_TRIPLES = [
    ("Python", "is_a", "high-level interpreted programming language", "Python Documentation", "https://docs.python.org/3/", "official", 0.99),
    ("Python", "created_by", "Guido van Rossum", "Python History & Docs", "https://docs.python.org/3/faq/general.html", "official", 0.99),
    ("Python", "first_released", "1991", "Python Software Foundation", "https://www.python.org/", "official", 0.99),
    ("FastAPI", "is_a", "Python web framework for building APIs", "FastAPI Documentation", "https://fastapi.tiangolo.com/", "official", 0.98),
    ("SQLite", "is_a", "embedded relational SQL database engine", "SQLite Documentation", "https://www.sqlite.org/about.html", "official", 0.99),
    ("PostgreSQL", "is_a", "open-source object-relational database system", "PostgreSQL Documentation", "https://www.postgresql.org/docs/", "official", 0.99),
    ("HTTP", "is_a", "stateless application-layer protocol for hypermedia transfer", "IETF RFC 9110", "https://www.rfc-editor.org/rfc/rfc9110", "official", 0.99),
    ("Speed of light", "equals", "299,792,458 meters per second in vacuum", "NIST CODATA", "https://physics.nist.gov/cgi-bin/cuu/Value?c", "official", 1.0),
    ("Water", "chemical_formula", "H2O", "IUPAC Compendium", "https://goldbook.iupac.org/", "official", 1.0),
    ("Water", "boiling_point_at_1atm", "100 degrees Celsius (373.15 K)", "NIST Chemistry WebBook", "https://webbook.nist.gov/", "official", 0.99),
    ("Earth", "is_a", "terrestrial planet in the Solar System", "NASA Planetary Fact Sheet", "https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html", "official", 0.99),
    ("Earth", "orbital_period", "365.256 days around the Sun", "NASA Planetary Fact Sheet", "https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html", "official", 0.99),
    ("Alan Turing", "known_for", "formalizing computation with the Turing machine and breaking Enigma", "Stanford Encyclopedia of Philosophy", "https://plato.stanford.edu/entries/turing/", "academic", 0.98),
    ("Binary search", "time_complexity", "O(log n) on a sorted sequence", "CLRS Introduction to Algorithms", "https://en.wikipedia.org/wiki/Binary_search_algorithm", "academic", 0.99),
    ("Quicksort", "average_time_complexity", "O(n log n)", "CLRS Introduction to Algorithms", "https://en.wikipedia.org/wiki/Quicksort", "academic", 0.99),
    ("NOVA AI", "is_a", "independent non-neural computational intelligence engine", "NOVA Core Architecture", "internal://docs/ARCHITECTURE.md", "official", 1.0),
    ("NOVA AI", "uses_architecture", "symbolic reasoning, structured knowledge graph, AST math, deterministic NLG, and SQLite memory", "NOVA Core Architecture", "internal://docs/ARCHITECTURE.md", "official", 1.0),
    ("Mammal", "is_a", "warm-blooded vertebrate animal", "Encyclopaedia Britannica", "https://www.britannica.com/animal/mammal", "encyclopedic", 0.98),
    ("Whale", "is_a", "mammal", "Encyclopaedia Britannica", "https://www.britannica.com/animal/whale", "encyclopedic", 0.99),
    ("Dolphin", "is_a", "mammal", "Encyclopaedia Britannica", "https://www.britannica.com/animal/dolphin", "encyclopedic", 0.99),
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def get_connection(db_path: str) -> sqlite3.Connection:
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_schema(conn: sqlite3.Connection, seed: bool = True) -> None:
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS knowledge_triples (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subject TEXT NOT NULL,
            predicate TEXT NOT NULL,
            object TEXT NOT NULL,
            source_name TEXT NOT NULL,
            source_url TEXT DEFAULT '',
            source_tier TEXT NOT NULL DEFAULT 'secondary',
            confidence REAL NOT NULL DEFAULT 0.5,
            status TEXT NOT NULL DEFAULT 'active',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            expires_at TEXT NULL,
            access_count INTEGER NOT NULL DEFAULT 0
        );

        CREATE INDEX IF NOT EXISTS idx_knowledge_subject ON knowledge_triples(subject);
        CREATE INDEX IF NOT EXISTS idx_knowledge_status ON knowledge_triples(status);

        CREATE TABLE IF NOT EXISTS research_cache (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            query_normalized TEXT NOT NULL UNIQUE,
            answer_summary TEXT NOT NULL,
            evidence_status TEXT NOT NULL,
            confidence REAL NOT NULL,
            sources_json TEXT NOT NULL,
            contradictions_json TEXT NOT NULL DEFAULT '[]',
            created_at TEXT NOT NULL,
            expires_at TEXT NOT NULL,
            hit_count INTEGER NOT NULL DEFAULT 1
        );

        CREATE TABLE IF NOT EXISTS conversations (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL DEFAULT 'New Session',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS conversation_messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
            role TEXT NOT NULL CHECK (role IN ('user', 'assistant', 'system')),
            content TEXT NOT NULL,
            intent TEXT DEFAULT '',
            evidence_status TEXT DEFAULT '',
            trace_json TEXT DEFAULT '{}',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS context_memory (
            conversation_id TEXT PRIMARY KEY REFERENCES conversations(id) ON DELETE CASCADE,
            active_entities_json TEXT NOT NULL DEFAULT '[]',
            active_topic TEXT DEFAULT '',
            active_language TEXT DEFAULT '',
            last_intent TEXT DEFAULT '',
            variables_json TEXT NOT NULL DEFAULT '{}',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS programming_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            language TEXT NOT NULL,
            task_key TEXT NOT NULL,
            code_snippet TEXT NOT NULL,
            validation_status TEXT NOT NULL,
            notes TEXT DEFAULT '',
            usage_count INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS reasoning_procedures (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            intent TEXT NOT NULL,
            problem_pattern TEXT NOT NULL,
            method TEXT NOT NULL,
            steps_json TEXT NOT NULL,
            success_count INTEGER NOT NULL DEFAULT 1,
            failure_count INTEGER NOT NULL DEFAULT 0,
            avg_latency_ms REAL NOT NULL DEFAULT 0.0,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE(intent, problem_pattern, method)
        );

        CREATE TABLE IF NOT EXISTS answer_evaluations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL,
            query_text TEXT NOT NULL,
            intent TEXT NOT NULL,
            reasoning_level TEXT NOT NULL,
            evidence_status TEXT NOT NULL,
            initial_confidence REAL NOT NULL,
            final_confidence REAL NOT NULL,
            reflection_passed INTEGER NOT NULL,
            issues_json TEXT NOT NULL DEFAULT '[]',
            user_verdict TEXT DEFAULT 'unrated',
            correction_text TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS mistake_patterns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pattern_key TEXT NOT NULL UNIQUE,
            category TEXT NOT NULL,
            description TEXT NOT NULL,
            remediation_rule TEXT NOT NULL,
            occurrences INTEGER NOT NULL DEFAULT 1,
            last_seen_at TEXT NOT NULL
        );
        """
    )

    if seed:
        existing = conn.execute("SELECT COUNT(*) AS cnt FROM knowledge_triples").fetchone()["cnt"]
        if existing == 0:
            now = utc_now_iso()
            conn.executemany(
                """
                INSERT INTO knowledge_triples
                (subject, predicate, object, source_name, source_url, source_tier, confidence, status, created_at, updated_at, expires_at, access_count)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'active', ?, ?, NULL, 0)
                """,
                [
                    (s, p, o, src_name, src_url, tier, conf, now, now)
                    for (s, p, o, src_name, src_url, tier, conf) in SEED_KNOWLEDGE_TRIPLES
                ],
            )
    conn.commit()
