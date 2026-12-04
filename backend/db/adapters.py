"""SQLite persistence adapters connecting Member 4's DB to Member 1 & Member 2."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Union

from .crud import (
    create_material,
    create_user,
    ensure_workspace,
    get_user_by_email,
    get_user_by_id,
    get_workspace,
    load_graph_snapshot,
    record_attempt,
    save_graph_snapshot,
    update_concept_mastery,
)
from .database import init_db


class SQLiteUserStore:
    """SQLite-backed user persistence adapter for Member 1's `AuthService`."""

    def __init__(self, db_path: Optional[Union[str, Path]] = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def get_by_email(self, email: str) -> Optional[Dict[str, Any]]:
        return get_user_by_email(email, db_path=self.db_path)

    def get_by_id(self, user_id: str) -> Optional[Dict[str, Any]]:
        return get_user_by_id(user_id, db_path=self.db_path)

    def create(
        self,
        user_id: str,
        name: str,
        email: str,
        salt_hex: str,
        password_hash_hex: str,
    ) -> Dict[str, Any]:
        return create_user(
            user_id=user_id,
            name=name,
            email=email,
            salt_hex=salt_hex,
            password_hash_hex=password_hash_hex,
            db_path=self.db_path,
        )


class SQLiteConceptGraphStore:
    """SQLite-backed DAG & mastery persistence adapter for `ConceptGraphManager`."""

    def __init__(self, db_path: Optional[Union[str, Path]] = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def load_graph(self, workspace_id: str) -> Optional[Dict[str, Any]]:
        return load_graph_snapshot(workspace_id, db_path=self.db_path)

    def save_graph(
        self,
        workspace_id: str,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, str]],
    ) -> None:
        save_graph_snapshot(workspace_id, nodes, edges, db_path=self.db_path)

    def update_mastery(
        self,
        workspace_id: str,
        concept_id: str,
        mastery_score: float,
        status: str,
        last_reviewed_at: Optional[datetime | str],
        attempts_count: int,
        correct_count: int,
    ) -> None:
        reviewed_str = (
            last_reviewed_at.isoformat()
            if isinstance(last_reviewed_at, datetime)
            else last_reviewed_at
        )
        normalized_status = status.upper()
        if normalized_status not in ("GAP", "DEVELOPING", "MASTERED"):
            normalized_status = "DEVELOPING"
        update_concept_mastery(
            concept_id=concept_id,
            mastery_score=mastery_score,
            status=normalized_status,  # type: ignore[arg-type]
            workspace_id=workspace_id,
            last_reviewed_at=reviewed_str,
            attempts_count=attempts_count,
            correct_count=correct_count,
            db_path=self.db_path,
        )

    def log_attempt(
        self,
        workspace_id: str,
        concept_id: str,
        question_id: str,
        difficulty: str,
        question_type: str,
        is_correct: bool,
        answer: str,
        mistake_type: Optional[str] = None,
    ) -> None:
        mapped_mistake = None
        if mistake_type:
            low = mistake_type.lower().replace(" ", "_")
            if low in ("missing_prerequisite", "conceptual_misconception", "careless_slip"):
                mapped_mistake = low
        qtype = "feynman" if str(question_type).lower() == "feynman" else "mcq"
        record_attempt(
            workspace_id=workspace_id,
            concept_id=concept_id,
            question_id=question_id,
            difficulty=difficulty,
            question_type=qtype,  # type: ignore[arg-type]
            is_correct=is_correct,
            answer=answer,
            mistake_type=mapped_mistake,  # type: ignore[arg-type]
            db_path=self.db_path,
        )


class SQLiteWorkspaceAdapter:
    """Implements Member 2's WorkspaceContextProvider and MaterialPersistenceProvider."""

    def __init__(self, db_path: Optional[Union[str, Path]] = None) -> None:
        self.db_path = db_path
        init_db(self.db_path)

    def get_workspace_mode(self, workspace_id: str) -> Any:
        ws = get_workspace(workspace_id, db_path=self.db_path)
        if ws is None:
            ws = ensure_workspace(workspace_id, db_path=self.db_path)
        mode_val = ws["mode"]
        try:
            from ocr_auditor.schemas import WorkspaceMode as OcrWorkspaceMode

            return OcrWorkspaceMode(mode_val)
        except ImportError:
            return mode_val

    def save_material_record(
        self,
        workspace_id: str,
        filename: str,
        source_type: Any,
        extracted_preview: str,
        audit_report: Any = None,
    ) -> None:
        raw_st = source_type.value if hasattr(source_type, "value") else str(source_type)
        mapping = {
            "textbook": "pdf",
            "slides": "pptx",
            "typed_notes": "typed",
            "handwritten_notes": "handwritten",
            "pdf": "pdf",
            "pptx": "pptx",
            "typed": "typed",
            "handwritten": "handwritten",
        }
        db_source_type = mapping.get(raw_st, "typed")
        ocr_payload = extracted_preview
        if audit_report is not None and hasattr(audit_report, "summary"):
            ocr_payload = f"{extracted_preview}\n\n[Audit Summary]: {audit_report.summary}"
        create_material(
            workspace_id=workspace_id,
            filename=filename,
            source_type=db_source_type,  # type: ignore[arg-type]
            ocr_text=ocr_payload,
            db_path=self.db_path,
        )
