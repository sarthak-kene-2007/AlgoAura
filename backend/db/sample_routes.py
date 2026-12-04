"""Member 4 FastAPI router for sample workspace loading, mode persistence, and workspace switching."""

from __future__ import annotations

from typing import Dict, List, Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from .crud import ensure_workspace, list_workspaces, update_workspace_mode
from .seed import seed_sample_workspace

router = APIRouter(prefix="/api/workspace", tags=["member4-workspaces"])


class LoadSampleRequest(BaseModel):
    mode: Literal["stem", "ielts"] = "stem"


class LoadSampleResponse(BaseModel):
    workspace_id: str
    name: str
    mode: Literal["stem", "ielts"]
    student: str
    concepts_count: int
    materials_count: int
    available_workspaces: Dict[str, str]


class WorkspaceModeRequest(BaseModel):
    mode: Literal["stem", "ielts"]


class WorkspaceSummary(BaseModel):
    id: str
    name: str
    mode: Literal["stem", "ielts"]
    created_at: str


@router.post("/sample/load", response_model=LoadSampleResponse)
def load_sample_workspace(
    payload: Optional[LoadSampleRequest] = None,
) -> LoadSampleResponse:
    """Seed SQLite with Alex's sample workspace and sync Member 1's graph cache."""
    selected_mode: Literal["stem", "ielts"] = payload.mode if payload else "stem"
    result = seed_sample_workspace(mode=selected_mode)

    # Clear cached in-memory NetworkX graph for the seeded workspaces so Member 1
    # reloads the freshly seeded SQLite concepts & edges immediately.
    try:
        from ai_engine.router import get_ai_services

        services = get_ai_services()
        for ws_id in result["available_workspaces"].values():
            services.graph_manager._graphs.pop(ws_id, None)
    except Exception:
        pass

    return LoadSampleResponse(**result)


@router.get("/{workspace_id}/mode", response_model=WorkspaceSummary)
def get_workspace_mode_endpoint(workspace_id: str) -> WorkspaceSummary:
    """Return workspace metadata and persisted STEM/IELTS mode from SQLite."""
    ws = ensure_workspace(workspace_id)
    return WorkspaceSummary(**ws)


@router.put("/{workspace_id}/mode", response_model=WorkspaceSummary)
def set_workspace_mode_endpoint(
    workspace_id: str, payload: WorkspaceModeRequest
) -> WorkspaceSummary:
    """Persist STEM/IELTS preset mode on the workspace in SQLite."""
    ws = update_workspace_mode(workspace_id, payload.mode)
    return WorkspaceSummary(**ws)


@router.get("/list", response_model=List[WorkspaceSummary])
def list_all_workspaces() -> List[WorkspaceSummary]:
    """List persisted workspaces for the frontend workspace switcher."""
    rows = list_workspaces()
    return [WorkspaceSummary(**row) for row in rows]
