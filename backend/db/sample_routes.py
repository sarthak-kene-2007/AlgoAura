"""Member 4 FastAPI router for the 1-click 'Load Sample Workspace' safety net."""

from __future__ import annotations

from typing import Dict, Literal, Optional

from fastapi import APIRouter
from pydantic import BaseModel

from .seed import seed_sample_workspace

router = APIRouter(prefix="/api/workspace", tags=["sample-workspace"])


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


@router.post("/sample/load", response_model=LoadSampleResponse)
def load_sample_workspace(payload: Optional[LoadSampleRequest] = None) -> LoadSampleResponse:
    """Seed SQLite with Alex's sample workspace and return its workspace_id."""
    selected_mode: Literal["stem", "ielts"] = payload.mode if payload else "stem"
    result = seed_sample_workspace(mode=selected_mode)
    return LoadSampleResponse(**result)
