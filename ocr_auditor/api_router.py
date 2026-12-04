"""FastAPI router exposing Member 2's Revision Radar endpoint on the shared app."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from ai_engine.router import AiEngineServices, get_ai_services
from ocr_auditor.schemas import RevisionPlanResponse
from ocr_auditor.workspace_service import handle_revision_plan

router = APIRouter(prefix="/api/workspace", tags=["member2-ocr-auditor"])


@router.get("/{workspace_id}/revision-plan", response_model=RevisionPlanResponse)
def get_workspace_revision_plan(
    workspace_id: str,
    services: AiEngineServices = Depends(get_ai_services),
) -> RevisionPlanResponse:
    """Return prioritized weak concepts, missing prerequisites, and grounded study guides."""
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
