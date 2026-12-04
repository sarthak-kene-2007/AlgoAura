"""CRUD helpers for Vyom AI's SQLite persistence layer."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Union

from .database import get_connection

WorkspaceMode = Literal["stem", "ielts"]
SourceType = Literal["pdf", "pptx", "typed", "handwritten"]
ConceptStatus = Literal["GAP", "DEVELOPING", "MASTERED"]
QuestionType = Literal["mcq", "feynman"]
MistakeType = Optional[Literal["missing_prerequisite", "conceptual_misconception", "careless_slip"]]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


# ---------------------------------------------------------------------------
# Workspaces
# ---------------------------------------------------------------------------


def create_workspace(
    name: str,
    mode: WorkspaceMode = "stem",
    workspace_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create (or replace) a workspace row and return it as a dict."""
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


def get_workspace(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch one workspace by ID, or None if missing."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT id, name, mode, created_at FROM workspaces WHERE id = ?",
            (workspace_id,),
        ).fetchone()
    return dict(row) if row else None


def list_workspaces(db_path: Optional[Union[str, Path]] = None) -> List[Dict[str, Any]]:
    """Return all workspaces ordered newest first."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            "SELECT id, name, mode, created_at FROM workspaces ORDER BY created_at DESC"
        ).fetchall()
    return [dict(r) for r in rows]


def update_workspace_mode(
    workspace_id: str,
    mode: WorkspaceMode,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Update a workspace's mode ('stem' or 'ielts') and return the updated row."""
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE workspaces SET mode = ? WHERE id = ?",
            (mode, workspace_id),
        )
        conn.commit()
    return get_workspace(workspace_id, db_path=db_path)


def delete_workspace(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> bool:
    """Delete a workspace and cascade to its materials, concepts, edges, and attempts."""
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
# Concepts & Prerequisite Edges
# ---------------------------------------------------------------------------


def _score_to_status(score: float) -> ConceptStatus:
    if score >= 0.75:
        return "MASTERED"
    if score >= 0.45:
        return "DEVELOPING"
    return "GAP"


def upsert_concept(
    workspace_id: str,
    label: str,
    mastery_score: float = 0.0,
    status: Optional[ConceptStatus] = None,
    last_reviewed_at: Optional[str] = None,
    concept_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Dict[str, Any]:
    """Create or update a concept node in the workspace DAG."""
    cid = concept_id or _new_id("concept")
    resolved_status = status or _score_to_status(mastery_score)
    reviewed = last_reviewed_at or _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO concepts (id, workspace_id, label, mastery_score, status, last_reviewed_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                label = excluded.label,
                mastery_score = excluded.mastery_score,
                status = excluded.status,
                last_reviewed_at = excluded.last_reviewed_at
            """,
            (cid, workspace_id, label, mastery_score, resolved_status, reviewed),
        )
        conn.commit()
    return get_concept(cid, db_path=db_path)  # type: ignore[return-value]


def get_concept(
    concept_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Fetch a single concept by ID."""
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT id, workspace_id, label, mastery_score, status, last_reviewed_at
            FROM concepts WHERE id = ?
            """,
            (concept_id,),
        ).fetchone()
    return dict(row) if row else None


def list_concepts(
    workspace_id: str,
    db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """Return all concept nodes in a workspace."""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            """
            SELECT id, workspace_id, label, mastery_score, status, last_reviewed_at
            FROM concepts
            WHERE workspace_id = ?
            ORDER BY label ASC
            """,
            (workspace_id,),
        ).fetchall()
    return [dict(r) for r in rows]


def update_concept_mastery(
    concept_id: str,
    mastery_score: float,
    status: Optional[ConceptStatus] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> Optional[Dict[str, Any]]:
    """Update mastery_score, derived/explicit status, and last_reviewed_at."""
    clamped = max(0.0, min(1.0, float(mastery_score)))
    resolved_status = status or _score_to_status(clamped)
    reviewed = _utc_now()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            UPDATE concepts
            SET mastery_score = ?, status = ?, last_reviewed_at = ?
            WHERE id = ?
            """,
            (clamped, resolved_status, reviewed, concept_id),
        )
        conn.commit()
    return get_concept(concept_id, db_path=db_path)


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
    """Build the GET /api/workspace/{id}/graph response payload from SQLite."""
    concepts = list_concepts(workspace_id, db_path=db_path)
    edges = list_concept_edges(workspace_id, db_path=db_path)
    materials = list_materials(workspace_id, db_path=db_path)
    source_names = [m["filename"] for m in materials]

    nodes = [
        {
            "id": c["id"],
            "label": c["label"],
            "mastery_score": round(float(c["mastery_score"]), 2),
            "status": c["status"],
            "sources": source_names,
        }
        for c in concepts
    ]
    return {"nodes": nodes, "edges": edges}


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
        row = conn.execute(
            "SELECT * FROM attempts WHERE id = ?", (aid,)
        ).fetchone()
    result = dict(row)
    result["is_correct"] = bool(result["is_correct"])
    return result


def list_attempts(
    workspace_id: str,
    concept_id: Optional[str] = None,
    db_path: Optional[Union[str, Path]] = None,
) -> List[Dict[str, Any]]:
    """List quiz attempts for a workspace (optionally filtered by concept)."""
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
