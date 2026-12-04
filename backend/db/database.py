"""SQLite connection and schema initialization for Vyom AI.

Uses only Python's built-in sqlite3 module for zero-ops local persistence.
Run directly to initialize the database:
    python -m backend.db.database
"""

from __future__ import annotations

import os
import sqlite3
from pathlib import Path
from typing import Optional, Union

DEFAULT_DB_PATH = Path(__file__).resolve().parent / "vyom_ai.db"

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    salt_hex TEXT NOT NULL,
    password_hash_hex TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS workspaces (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    mode TEXT NOT NULL CHECK (mode IN ('stem', 'ielts')),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS materials (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    filename TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (source_type IN ('pdf', 'pptx', 'typed', 'handwritten')),
    ocr_text TEXT NOT NULL,
    preview_path TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS concepts (
    id TEXT NOT NULL,
    workspace_id TEXT NOT NULL,
    label TEXT NOT NULL,
    mastery_score REAL NOT NULL DEFAULT 0.0,
    status TEXT NOT NULL CHECK (status IN ('GAP', 'DEVELOPING', 'MASTERED')),
    last_reviewed_at TEXT,
    PRIMARY KEY (workspace_id, id),
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS concept_details (
    workspace_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    category TEXT NOT NULL DEFAULT 'Core Concept',
    source_references_json TEXT NOT NULL DEFAULT '[]',
    attempts_count INTEGER NOT NULL DEFAULT 0,
    correct_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (workspace_id, concept_id),
    FOREIGN KEY (workspace_id, concept_id) REFERENCES concepts(workspace_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS concept_edges (
    workspace_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    target_id TEXT NOT NULL,
    PRIMARY KEY (workspace_id, source_id, target_id),
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, source_id) REFERENCES concepts(workspace_id, id) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, target_id) REFERENCES concepts(workspace_id, id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY,
    workspace_id TEXT NOT NULL,
    concept_id TEXT NOT NULL,
    question_id TEXT NOT NULL,
    difficulty TEXT NOT NULL,
    type TEXT NOT NULL CHECK (type IN ('mcq', 'feynman')),
    is_correct INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
    mistake_type TEXT CHECK (
        mistake_type IN ('missing_prerequisite', 'conceptual_misconception', 'careless_slip')
        OR mistake_type IS NULL
    ),
    answer TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (workspace_id) REFERENCES workspaces(id) ON DELETE CASCADE,
    FOREIGN KEY (workspace_id, concept_id) REFERENCES concepts(workspace_id, id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
CREATE INDEX IF NOT EXISTS idx_materials_workspace ON materials(workspace_id);
CREATE INDEX IF NOT EXISTS idx_concepts_workspace ON concepts(workspace_id);
CREATE INDEX IF NOT EXISTS idx_edges_workspace ON concept_edges(workspace_id);
CREATE INDEX IF NOT EXISTS idx_attempts_workspace ON attempts(workspace_id);
CREATE INDEX IF NOT EXISTS idx_attempts_concept ON attempts(concept_id);
"""


def get_db_path(db_path: Optional[Union[str, Path]] = None) -> Path:
    """Resolve the SQLite file path from argument, VYOM_DB_PATH env var, or default."""
    if db_path is not None:
        return Path(db_path)
    env_path = os.getenv("VYOM_DB_PATH", "").strip()
    if env_path:
        return Path(env_path)
    return DEFAULT_DB_PATH


def get_connection(db_path: Optional[Union[str, Path]] = None) -> sqlite3.Connection:
    """Open a SQLite connection with Row factory and foreign-key enforcement."""
    resolved = get_db_path(db_path)
    resolved.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(resolved))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db(db_path: Optional[Union[str, Path]] = None) -> Path:
    """Create all Vyom AI SQLite tables if they do not already exist."""
    resolved = get_db_path(db_path)
    with get_connection(resolved) as conn:
        conn.executescript(SCHEMA_SQL)
        conn.commit()
    return resolved


if __name__ == "__main__":
    path = init_db()
    print(f"[Vyom AI] Initialized SQLite database at: {path}")
