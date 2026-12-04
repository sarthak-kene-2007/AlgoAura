"""FastAPI router and service container for VYOM AI workspace routes.

Exposes the agreed workspace routes matching `frontend/src/lib/workspaceClient.ts`:
- POST /api/workspace/{workspace_id}/upload  (delegates to Member 2's workspace_service)
- GET  /api/workspace/{workspace_id}/graph
- POST /api/workspace/{workspace_id}/quiz/next
- POST /api/workspace/{workspace_id}/quiz/submit
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Depends, HTTPException, Request

from ai_engine.agents import GeminiAgentLLMClient, VyomAgentOrchestrator
from ai_engine.concept_graph import ConceptGraphManager, GeminiGraphExtractorLLMClient
from ai_engine.schemas import (
    GraphResponse,
    QuizNextRequest,
    QuizQuestion,
    QuizSubmitRequest,
    QuizSubmitResponse,
)
from ai_engine.vector_store import ChromaVectorStore


@dataclass
class AiEngineServices:
    """Container holding Member 1's ChromaDB, NetworkX, and LangGraph singletons."""

    vector_store: ChromaVectorStore
    graph_manager: ConceptGraphManager
    orchestrator: VyomAgentOrchestrator
    graph_persistence: Any | None = None
    workspace_adapter: Any | None = None


def create_ai_services(
    persist_directory: str | Path | None = None,
    collection_name: str = "vyom_study_chunks",
    use_gemini_if_configured: bool = True,
    graph_persistence: Any | None = None,
    workspace_adapter: Any | None = None,
) -> AiEngineServices:
    """Instantiate Member 1's vector store, concept graph manager, and LangGraph orchestrator."""
    graph_llm = None
    agent_llm = None
    if use_gemini_if_configured and os.getenv("GEMINI_API_KEY", "").strip():
        graph_llm = GeminiGraphExtractorLLMClient()
        agent_llm = GeminiAgentLLMClient()

    vector_store = ChromaVectorStore(
        persist_directory=persist_directory,
        collection_name=collection_name,
    )
    graph_manager = ConceptGraphManager(
        llm_client=graph_llm,
        persistence=graph_persistence,
    )
    orchestrator = VyomAgentOrchestrator(
        vector_store=vector_store,
        graph_manager=graph_manager,
        llm_client=agent_llm,
    )
    return AiEngineServices(
        vector_store=vector_store,
        graph_manager=graph_manager,
        orchestrator=orchestrator,
        graph_persistence=graph_persistence,
        workspace_adapter=workspace_adapter,
    )


@lru_cache(maxsize=1)
def get_ai_services() -> AiEngineServices:
    """Return process-wide singleton services backed by SQLite & optional VYOM_CHROMA_DIR."""
    persist_dir = os.getenv("VYOM_CHROMA_DIR", "").strip() or None
    graph_persistence = None
    workspace_adapter = None
    try:
        from backend.db.adapters import SQLiteConceptGraphStore, SQLiteWorkspaceAdapter

        graph_persistence = SQLiteConceptGraphStore()
        workspace_adapter = SQLiteWorkspaceAdapter()
    except Exception:
        pass
    return create_ai_services(
        persist_directory=persist_dir,
        graph_persistence=graph_persistence,
        workspace_adapter=workspace_adapter,
    )


router = APIRouter(prefix="/api/workspace", tags=["member1-ai-langgraph"])


@router.post("/{workspace_id}/upload")
async def upload_workspace_material(
    workspace_id: str,
    request: Request,
    services: AiEngineServices = Depends(get_ai_services),
) -> Any:
    """Upload study material and delegate OCR/ingestion/auditing to Member 2's service."""
    try:
        from ocr_auditor import IngestionError, SourceType, handle_workspace_upload
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail=(
                "Member 2 OCR/ingestion dependencies are not installed in this environment: "
                f"{exc}"
            ),
        ) from exc

    try:
        form = await request.form()
    except RuntimeError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Multipart upload unavailable: {exc}",
        ) from exc

    upload_file = form.get("file")
    if upload_file is None or not hasattr(upload_file, "read"):
        raise HTTPException(status_code=400, detail="Missing 'file' upload field.")

    raw_bytes = await upload_file.read()
    filename = getattr(upload_file, "filename", None) or "upload"

    raw_source = form.get("source_type")
    source_type: SourceType | None = None
    if isinstance(raw_source, str) and raw_source.strip():
        try:
            source_type = SourceType(raw_source.strip())
        except ValueError as exc:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid source_type '{raw_source}'.",
            ) from exc

    try:
        return handle_workspace_upload(
            workspace_id=workspace_id,
            file_bytes=raw_bytes,
            filename=filename,
            source_type=source_type,
            chunk_writer=services.vector_store,
            graph_updater=services.graph_manager,
            retriever=services.vector_store,
            concept_provider=services.graph_manager,
            workspace_provider=services.workspace_adapter,
            material_persistence=services.workspace_adapter,
        )
    except IngestionError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{workspace_id}/graph", response_model=GraphResponse)
def get_workspace_graph(
    workspace_id: str,
    services: AiEngineServices = Depends(get_ai_services),
) -> GraphResponse:
    """Return the workspace's 8-12 concept DAG with mastery scores, status, and citations."""
    if not services.graph_manager.has_graph(workspace_id):
        chunks = services.vector_store.get_workspace_chunks(workspace_id, limit=100)
        if chunks:
            services.graph_manager.update_from_chunks(workspace_id, chunks)

    return services.graph_manager.get_graph_response(
        workspace_id, vector_store=services.vector_store
    )


@router.post("/{workspace_id}/quiz/next", response_model=QuizQuestion)
def generate_next_quiz(
    workspace_id: str,
    payload: QuizNextRequest = Body(default_factory=QuizNextRequest),
    services: AiEngineServices = Depends(get_ai_services),
) -> QuizQuestion:
    """Generate the next MCQ or Feynman question using the Quiz Generator Agent."""
    if not services.graph_manager.has_graph(workspace_id):
        chunks = services.vector_store.get_workspace_chunks(workspace_id, limit=100)
        if chunks:
            services.graph_manager.update_from_chunks(workspace_id, chunks)

    try:
        question, _ = services.orchestrator.generate_next_quiz(
            workspace_id=workspace_id,
            concept_id=payload.concept_id,
            question_type=payload.resolved_mode,
            difficulty=payload.difficulty,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return question


@router.post("/{workspace_id}/quiz/submit", response_model=QuizSubmitResponse)
def submit_quiz_answer(
    workspace_id: str,
    payload: QuizSubmitRequest,
    services: AiEngineServices = Depends(get_ai_services),
) -> QuizSubmitResponse:
    """Evaluate student answer via Diagnostic Agent, run Remediation Tutor, and emit reasoning trace."""
    try:
        result = services.orchestrator.evaluate_submission(
            workspace_id=workspace_id,
            question_id=payload.question_id,
            concept_id=payload.concept_id,
            student_answer=payload.resolved_answer,
            question_prompt=payload.question_prompt,
            question_type=payload.resolved_mode,
            difficulty=payload.difficulty,
            correct_answer=payload.correct_answer,
            rubric_keywords=payload.rubric_keywords,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if services.graph_persistence is not None:
        try:
            services.graph_persistence.log_attempt(
                workspace_id=workspace_id,
                concept_id=payload.concept_id,
                question_id=payload.question_id,
                difficulty=(payload.difficulty.value if payload.difficulty else "Medium"),
                question_type=payload.resolved_mode.value,
                is_correct=result.is_correct,
                answer=payload.resolved_answer,
                mistake_type=result.diagnostic.mistake_type.value,
            )
        except Exception:
            pass
    return result


@router.get("/{workspace_id}/revision-plan")
def get_workspace_revision_plan(
    workspace_id: str,
    services: AiEngineServices = Depends(get_ai_services),
) -> Any:
    """Generate a prioritized Revision Radar plan using Member 2's service + SQLite mode."""
    try:
        from ocr_auditor import handle_revision_plan
    except ImportError as exc:
        raise HTTPException(
            status_code=503,
            detail=f"Member 2 revision radar dependencies unavailable: {exc}",
        ) from exc

    if not services.graph_manager.has_graph(workspace_id):
        chunks = services.vector_store.get_workspace_chunks(workspace_id, limit=100)
        if chunks:
            services.graph_manager.update_from_chunks(workspace_id, chunks)

    return handle_revision_plan(
        workspace_id=workspace_id,
        mastery_provider=services.graph_manager,
        retriever=services.vector_store,
        workspace_provider=services.workspace_adapter,
    )
