"""CRUD helpers for Vyom AI's SQLite persistence layer."""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union

from .database import get_connection, init_db

WorkspaceMode = Literal["stem", "ielts"]
SourceType = Literal["pdf", "pptx", "typed", "handwritten"]
ConceptStatus = Literal["GAP", "DEVELOPING", "MASTERED"]
QuestionType = Literal["mcq", "feynman"]
MistakeType = Optional[
    Literal["missing_prerequisite", "conceptual_misconception", "careless_slip"]
]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def _score_to_status(score: float) -> ConceptStatus:
    """Match Member 1's thresholds: <0.45 GAP, <0.80 DEVELOPING, >=0.80 MASTERED."""
    if score < 0.45:
        return "GAP"
    if score < 0.80:
        return "DEVELOPING"
    return "MASTERED"


# ---------------------------------------------------------------------------
# Users (aligned with Member 1's ai_engine/auth.py: user_id, name, email)
# ---------------------------------------------------------------------------


def create_user(
    user_id: str,
    name: str,
    email: str,
    salt_hex: str,
    password_hash_hex: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Insert a registered user into SQLite and return the stored row."""
    init_db(db_path)
    normalized_email = email.strip().lower()
    created_at = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO users (user_id, name, email, salt_hex, password_hash_hex, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, name.strip(), normalized_email, salt_hex, password_hash_hex, created_at),
        )
        conn.commit()
    return get_user_by_email(normalized_email, db_path=db_path)  # type: ignore[return-value]


def get_user_by_email(
    email: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a stored user by normalized email, or None if not found."""
    init_db(db_path)
    normalized_email = email.strip().lower()
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT user_id, name, email, salt_hex, password_hash_hex, created_at
            FROM users WHERE email = ?
            """,
            (normalized_email,),
        ).fetchone()
    return dict(row) if row else None


def get_user_by_id(
    user_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a stored user by user_id, or None if not found."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT user_id, name, email, salt_hex, password_hash_hex, created_at
            FROM users WHERE user_id = ?
            """,
            (user_id,),
        ).fetchone()
    return dict(row) if row else None


def list_users(db_path: Optional[Union[str, Path]] = None) -> List[Dict[str, Any]]:
    """List public user metadata (without password hashes)."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT user_id, name, email, created_at FROM users ORDER BY created_at ASC"
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Workspaces
# ---------------------------------------------------------------------------


def create_workspace(
    name: str,
    mode: WorkspaceMode = "stem",
    workspace_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create (or update) a workspace row and return it as a dict."""
    init_db(db_path)
    wid = workspace_id or _new_id("ws")
    created_at = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO workspaces (id, name, mode, created_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET name = excluded.name, mode = excluded.mode
            """,
            (wid, name, mode, created_at),
        )
        conn.commit()
    return get_workspace(wid, db_path=db_path)  # type: ignore[return-value]


def ensure_workspace(
    workspace_id: str,
    name: Optional[str] = None,
    mode: WorkspaceMode = "stem",
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Return an existing workspace or create a default row if missing."""
    existing = get_workspace(workspace_id, db_path=db_path)
    if existing is not None:
        return existing
    inferred_mode: WorkspaceMode = (
        "ielts" if "ielts" in workspace_id.lower() else mode
    )
    return create_workspace(
        name=name or f"Workspace {workspace_id}",
        mode=inferred_mode,
        workspace_id=workspace_id,
        db_path=db_path,
    )


def get_workspace(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch one workspace by ID, or None if missing."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, mode, created_at FROM workspaces WHERE id = ?",
            (workspace_id,),
        ).fetchone()
    return dict(row) if row else None


def list_workspaces(db_path: Optional[Union[str, Path]] = None) -> List[Dict[str, Any]]:
    """Return all workspaces ordered newest first."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, name, mode, created_at FROM workspaces ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def update_workspace_mode(
    workspace_id: str,
    mode: WorkspaceMode,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create if absent and update a workspace's mode ('stem' or 'ielts')."""
    ensure_workspace(workspace_id, mode=mode, db_path=db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE workspaces SET mode = ? WHERE id = ?",
            (mode, workspace_id),
        )
        conn.commit()
    return get_workspace(workspace_id, db_path=db_path)  # type: ignore[return-value]


def delete_workspace(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> bool:
    """Delete a workspace and cascade to its materials, concepts, edges, and attempts."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        cur = conn.execute("DELETE FROM workspaces WHERE id = ?", (workspace_id,))
        conn.commit()
        return cur.rowcount > 0


# ---------------------------------------------------------------------------
# Materials
# ---------------------------------------------------------------------------


def create_material(
    workspace_id: str,
    filename: str,
    source_type: SourceType,
    ocr_text: str,
    preview_path: Optional[str] = None,
    material_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Insert or update a study material (PDF, PPTX, typed note, or handwritten photo)."""
    ensure_workspace(workspace_id, db_path=db_path)
    mid = material_id or _new_id("mat")
    created_at = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO materials (id, workspace_id, filename, source_type, ocr_text, preview_path, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                filename = excluded.filename,
                source_type = excluded.source_type,
                ocr_text = excluded.ocr_text,
                preview_path = excluded.preview_path
            """,
            (mid, workspace_id, filename, source_type, ocr_text, preview_path, created_at),
        )
        conn.commit()
    return get_material(mid, db_path=db_path)  # type: ignore[return-value]


def get_material(
    material_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a single material by ID."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, workspace_id, filename, source_type, ocr_text, preview_path, created_at
            FROM materials WHERE id = ?
            """,
            (material_id,),
        ).fetchone()
    return dict(row) if row else None


def list_materials(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """List all uploaded materials for a workspace."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, workspace_id, filename, source_type, ocr_text, preview_path, created_at
            FROM materials
            WHERE workspace_id = ?
            ORDER BY created_at ASC
            """,
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Concepts, Graph Snapshots & Prerequisite Edges
# ---------------------------------------------------------------------------


def upsert_concept(
    workspace_id: str,
    label: str,
    mastery_score: float = 0.0,
    status: Optional[ConceptStatus] = None,
    last_reviewed_at: Optional[str] = None,
    concept_id: Optional[str] = None,
    description: str = "",
    category: str = "Core Concept",
    source_references: Optional[List[Dict[str, Any]]] = None,
    attempts_count: int = 0,
    correct_count: int = 0,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create or update a concept node (plus optional NetworkX metadata) in SQLite."""
    ensure_workspace(workspace_id, db_path=db_path)
    cid = concept_id or _new_id("concept")
    resolved_status = status or _score_to_status(mastery_score)
    reviewed = last_reviewed_at
    refs_json = json.dumps(source_references or [])

    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO concepts (id, workspace_id, label, mastery_score, status, last_reviewed_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(workspace_id, id) DO UPDATE SET
                label = excluded.label,
                mastery_score = excluded.mastery_score,
                status = excluded.status,
                last_reviewed_at = excluded.last_reviewed_at
            """,
            (cid, workspace_id, label, mastery_score, resolved_status, reviewed),
        )
        conn.execute(
            """
            INSERT INTO concept_details (
                workspace_id, concept_id, description, category,
                source_references_json, attempts_count, correct_count
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(workspace_id, concept_id) DO UPDATE SET
                description = excluded.description,
                category = excluded.category,
                source_references_json = excluded.source_references_json,
                attempts_count = excluded.attempts_count,
                correct_count = excluded.correct_count
            """,
            (
                workspace_id,
                cid,
                description,
                category,
                refs_json,
                attempts_count,
                correct_count,
            ),
        )
        conn.commit()
    return get_concept(cid, workspace_id=workspace_id, db_path=db_path)  # type: ignore[return-value]


def get_concept(
    concept_id: str,
    workspace_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a single concept by ID (optionally scoped by workspace_id)."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        if workspace_id is not None:
            row = conn.execute(
                """
                SELECT c.id, c.workspace_id, c.label, c.mastery_score, c.status, c.last_reviewed_at,
                       COALESCE(d.description, '') AS description,
                       COALESCE(d.category, 'Core Concept') AS category,
                       COALESCE(d.source_references_json, '[]') AS source_references_json,
                       COALESCE(d.attempts_count, 0) AS attempts_count,
                       COALESCE(d.correct_count, 0) AS correct_count
                FROM concepts c
                LEFT JOIN concept_details d
                    ON c.workspace_id = d.workspace_id AND c.id = d.concept_id
                WHERE c.workspace_id = ? AND c.id = ?
                """,
                (workspace_id, concept_id),
            ).fetchone()
        else:
            row = conn.execute(
                """
                SELECT c.id, c.workspace_id, c.label, c.mastery_score, c.status, c.last_reviewed_at,
                       COALESCE(d.description, '') AS description,
                       COALESCE(d.category, 'Core Concept') AS category,
                       COALESCE(d.source_references_json, '[]') AS source_references_json,
                       COALESCE(d.attempts_count, 0) AS attempts_count,
                       COALESCE(d.correct_count, 0) AS correct_count
                FROM concepts c
                LEFT JOIN concept_details d
                    ON c.workspace_id = d.workspace_id AND c.id = d.concept_id
                WHERE c.id = ?
                LIMIT 1
                """,
                (concept_id,),
            ).fetchone()
    if not row:
        return None
    item = dict(row)
    item["source_references"] = json.loads(item.pop("source_references_json", "[]"))
    return item


def list_concepts(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """Return all concept nodes and metadata in a workspace."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT c.id, c.workspace_id, c.label, c.mastery_score, c.status, c.last_reviewed_at,
                   COALESCE(d.description, '') AS description,
                   COALESCE(d.category, 'Core Concept') AS category,
                   COALESCE(d.source_references_json, '[]') AS source_references_json,
                   COALESCE(d.attempts_count, 0) AS attempts_count,
                   COALESCE(d.correct_count, 0) AS correct_count
            FROM concepts c
            LEFT JOIN concept_details d
                ON c.workspace_id = d.workspace_id AND c.id = d.concept_id
            WHERE c.workspace_id = ?
            ORDER BY c.rowid ASC
            """,
            (workspace_id,),
        ).fetchall()
    results = []
    for row in rows:
        item = dict(row)
        item["source_references"] = json.loads(item.pop("source_references_json", "[]"))
        results.append(item)
    return results


def update_concept_mastery(
    concept_id: str,
    mastery_score: float,
    status: Optional[ConceptStatus] = None,
    workspace_id: Optional[str] = None,
    last_reviewed_at: Optional[str] = None,
    attempts_count: Optional[int] = None,
    correct_count: Optional[int] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Update mastery_score, status, last_reviewed_at, and optional attempt counters."""
    clamped = max(0.0, min(1.0, float(mastery_score)))
    resolved_status = status or _score_to_status(clamped)
    reviewed = last_reviewed_at or _utc_now()

    with get_connection(db_path) as conn:
        if workspace_id is not None:
            conn.execute(
                """
                UPDATE concepts
                SET mastery_score = ?, status = ?, last_reviewed_at = ?
                WHERE workspace_id = ? AND id = ?
                """,
                (clamped, resolved_status, reviewed, workspace_id, concept_id),
            )
            if attempts_count is not None and correct_count is not None:
                conn.execute(
                    """
                    UPDATE concept_details
                    SET attempts_count = ?, correct_count = ?
                    WHERE workspace_id = ? AND concept_id = ?
                    """,
                    (attempts_count, correct_count, workspace_id, concept_id),
                )
        else:
            conn.execute(
                """
                UPDATE concepts
                SET mastery_score = ?, status = ?, last_reviewed_at = ?
                WHERE id = ?
                """,
                (clamped, resolved_status, reviewed, concept_id),
            )
        conn.commit()
    return get_concept(concept_id, workspace_id=workspace_id, db_path=db_path)


def add_concept_edge(
    workspace_id: str,
    source_id: str,
    target_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, str]:
    """Insert a directed prerequisite edge (source_id -> target_id)."""
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT OR IGNORE INTO concept_edges (workspace_id, source_id, target_id)
            VALUES (?, ?, ?)
            """,
            (workspace_id, source_id, target_id),
        )
        conn.commit()
    return {"workspace_id": workspace_id, "source": source_id, "target": target_id}


def list_concept_edges(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, str]]:
    """Return all prerequisite -> dependent edges for a workspace."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT source_id AS source, target_id AS target
            FROM concept_edges
            WHERE workspace_id = ?
            """,
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def save_graph_snapshot(
    workspace_id: str,
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, str]],
    db_path: Optional[Union[str, Path]] = None,
) -> None:
    """Replace the persisted concept DAG for a workspace atomically."""
    ensure_workspace(workspace_id, db_path=db_path)
    with get_connection(db_path) as conn:
        conn.execute(
            "DELETE FROM concept_edges WHERE workspace_id = ?", (workspace_id,)
        )
        conn.execute(
            "DELETE FROM concepts WHERE workspace_id = ?", (workspace_id,)
        )

        for node in nodes:
            score = float(node.get("mastery_score", 0.0))
            status = str(node.get("status") or _score_to_status(score)).upper()
            if status not in ("GAP", "DEVELOPING", "MASTERED"):
                status = _score_to_status(score)
            reviewed = node.get("last_reviewed_at")
            if isinstance(reviewed, datetime):
                reviewed = reviewed.isoformat()

            conn.execute(
                """
                INSERT INTO concepts (id, workspace_id, label, mastery_score, status, last_reviewed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    node["id"],
                    workspace_id,
                    node["label"],
                    score,
                    status,
                    reviewed,
                ),
            )
            conn.execute(
                """
                INSERT INTO concept_details (
                    workspace_id, concept_id, description, category,
                    source_references_json, attempts_count, correct_count
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    workspace_id,
                    node["id"],
                    str(node.get("description", "")),
                    str(node.get("category", "Core Concept")),
                    json.dumps(node.get("source_references") or []),
                    int(node.get("attempts_count", 0)),
                    int(node.get("correct_count", 0)),
                ),
            )

        for edge in edges:
            conn.execute(
                """
                INSERT OR IGNORE INTO concept_edges (workspace_id, source_id, target_id)
                VALUES (?, ?, ?)
                """,
                (workspace_id, edge["source"], edge["target"]),
            )
        conn.commit()


def load_graph_snapshot(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Load persisted nodes and edges for a workspace, or None if no concepts exist yet."""
    nodes = list_concepts(workspace_id, db_path=db_path)
    if not nodes:
        return None
    edges = list_concept_edges(workspace_id, db_path=db_path)
    return {"workspace_id": workspace_id, "nodes": nodes, "edges": edges}


def get_prerequisite_ids(
    workspace_id: str,
    concept_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> List[str]:
    """Return direct prerequisite concept IDs for a given concept."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT source_id
            FROM concept_edges
            WHERE workspace_id = ? AND target_id = ?
            """,
            (workspace_id, concept_id),
        ).fetchall()
    return [r["source_id"] for r in rows]


def get_graph_payload(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Build a graph payload from SQLite compatible with Member 3 & Member 4 contracts."""
    concepts = list_concepts(workspace_id, db_path=db_path)
    edges = list_concept_edges(workspace_id, db_path=db_path)
    materials = list_materials(workspace_id, db_path=db_path)
    fallback_sources = [m["filename"] for m in materials]

    nodes = []
    for c in concepts:
        prereq_ids = [e["source"] for e in edges if e["target"] == c["id"]]
        nodes.append(
            {
                "id": c["id"],
                "concept_id": c["id"],
                "label": c["label"],
                "mastery_score": round(float(c["mastery_score"]), 2),
                "status": c["status"],
                "prerequisite_ids": prereq_ids,
                "source_references": c.get("source_references") or [],
                "sources": fallback_sources,
                "learning_summary": c.get("description", ""),
                "last_reviewed_at": c.get("last_reviewed_at"),
            }
        )
    return {"workspace_id": workspace_id, "nodes": nodes, "edges": edges}


def get_weak_concepts(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """Return GAP and DEVELOPING concepts sorted by lowest mastery first."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, workspace_id, label, mastery_score, status, last_reviewed_at
            FROM concepts
            WHERE workspace_id = ? AND status IN ('GAP', 'DEVELOPING')
            ORDER BY
                CASE status WHEN 'GAP' THEN 0 ELSE 1 END,
                mastery_score ASC
            """,
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Quiz Attempts
# ---------------------------------------------------------------------------


def record_attempt(
    workspace_id: str,
    concept_id: str,
    question_id: str,
    difficulty: str,
    question_type: QuestionType,
    is_correct: bool,
    answer: str,
    mistake_type: MistakeType = None,
    attempt_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Record a student's MCQ or Feynman quiz attempt."""
    aid = attempt_id or _new_id("att")
    created_at = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO attempts (
                id, workspace_id, concept_id, question_id, difficulty,
                type, is_correct, mistake_type, answer, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                aid,
                workspace_id,
                concept_id,
                question_id,
                difficulty,
                question_type,
                1 if is_correct else 0,
                mistake_type,
                answer,
                created_at,
            ),
        )
        conn.commit()
        row = conn.execute("SELECT * FROM attempts WHERE id = ?", (aid,)).fetchone()
    result = dict(row)
    result["is_correct"] = bool(result["is_correct"])
    return result


def list_attempts(
    workspace_id: str,
    concept_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """List quiz attempts for a workspace (optionally filtered by concept)."""
    init_db(db_path)
    with get_connection(db_path) as conn:
        if concept_id:
            rows = conn.execute(
                """
                SELECT * FROM attempts
                WHERE workspace_id = ? AND concept_id = ?
                ORDER BY created_at DESC
                """,
                (workspace_id, concept_id),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM attempts
                WHERE workspace_id = ?
                ORDER BY created_at DESC
                """,
                (workspace_id,),
            ).fetchall()
    results = []
    for r in rows:
        item = dict(r)
        item["is_correct"] = bool(item["is_correct"])
        results.append(item)
    return results
