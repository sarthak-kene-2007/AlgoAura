"""FastAPI router and service container for Member 1's exclusive APIs (VYOM AI).

Implements ONLY Member 1's assigned endpoints:
- GET  /api/workspace/{workspace_id}/graph
- POST /api/workspace/{workspace_id}/quiz/next
- POST /api/workspace/{workspace_id}/quiz/submit
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from fastapi import APIRouter, Body, Depends, HTTPException

from ai_engine.agents import GeminiAgentLLMClient, VyomAgentOrchestrator
from ai_engine.concept_graph import ConceptGraphManager, GeminiGraphExtractorLLMClient
from ai_engine.schemas import (
    GraphResponse,
    QuizNextRequest,
    QuizNextResponse,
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


def create_ai_services(
    persist_directory: str | Path | None = None,
    collection_name: str = "vyom_study_chunks",
    use_gemini_if_configured: bool = True,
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
    graph_manager = ConceptGraphManager(llm_client=graph_llm)
    orchestrator = VyomAgentOrchestrator(
        vector_store=vector_store,
        graph_manager=graph_manager,
        llm_client=agent_llm,
    )
    return AiEngineServices(
        vector_store=vector_store,
        graph_manager=graph_manager,
        orchestrator=orchestrator,
    )


@lru_cache(maxsize=1)
def get_ai_services() -> AiEngineServices:
    """Return process-wide singleton services (overridable via FastAPI dependency_overrides)."""
    persist_dir = os.getenv("VYOM_CHROMA_DIR", "").strip() or None
    return create_ai_services(persist_directory=persist_dir)


router = APIRouter(prefix="/api/workspace", tags=["member1-ai-langgraph"])


@router.get("/{workspace_id}/graph", response_model=GraphResponse)
def get_workspace_graph(
    workspace_id: str,
    services: AiEngineServices = Depends(get_ai_services),
) -> GraphResponse:
    """Return the workspace's 8-12 concept DAG with mastery scores and states."""
    # If chunks exist in ChromaDB and graph has not yet been built from them, extract now
    if workspace_id not in services.graph_manager._graphs:
        chunks = services.vector_store.get_workspace_chunks(workspace_id, limit=100)
        if chunks:
            services.graph_manager.update_from_chunks(workspace_id, chunks)

    return services.graph_manager.get_graph_response(workspace_id)


@router.post("/{workspace_id}/quiz/next", response_model=QuizNextResponse)
def generate_next_quiz(
    workspace_id: str,
    payload: QuizNextRequest = Body(default_factory=QuizNextRequest),
    services: AiEngineServices = Depends(get_ai_services),
) -> QuizNextResponse:
    """Generate the next MCQ or Feynman question using the Quiz Generator Agent."""
    if workspace_id not in services.graph_manager._graphs:
        chunks = services.vector_store.get_workspace_chunks(workspace_id, limit=100)
        if chunks:
            services.graph_manager.update_from_chunks(workspace_id, chunks)

    try:
        question, reason = services.orchestrator.generate_next_quiz(
            workspace_id=workspace_id,
            concept_id=payload.concept_id,
            question_type=payload.question_type,
            difficulty=payload.difficulty,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return QuizNextResponse(
        workspace_id=workspace_id,
        question=question,
        selected_reason=reason,
    )


@router.post("/{workspace_id}/quiz/submit", response_model=QuizSubmitResponse)
def submit_quiz_answer(
    workspace_id: str,
    payload: QuizSubmitRequest,
    services: AiEngineServices = Depends(get_ai_services),
) -> QuizSubmitResponse:
    """Evaluate student answer via Diagnostic Agent & run Remediation Tutor if needed."""
    try:
        diagnostic, remediation, updated_node = services.orchestrator.evaluate_submission(
            workspace_id=workspace_id,
            question_id=payload.question_id,
            concept_id=payload.concept_id,
            student_answer=payload.student_answer,
            question_prompt=payload.question_prompt,
            question_type=payload.question_type,
            difficulty=payload.difficulty,
            correct_answer=payload.correct_answer,
            rubric_keywords=payload.rubric_keywords,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return QuizSubmitResponse(
        workspace_id=workspace_id,
        question_id=payload.question_id,
        concept_id=payload.concept_id,
        diagnostic=diagnostic,
        remediation=remediation,
        updated_node=updated_node,
    )
