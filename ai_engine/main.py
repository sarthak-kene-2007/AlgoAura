"""FastAPI application entrypoint for Member 1's AI & LangGraph backend."""

from __future__ import annotations

from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

load_dotenv(override=False)

from ai_engine.auth import auth_router
from ai_engine.router import router as member1_router
from ocr_auditor.api_router import router as member2_router
from backend.db.sample_routes import router as sample_router


def create_app() -> FastAPI:
    """Create and configure Member 1's FastAPI application."""
    app = FastAPI(
        title="VYOM AI – Member 1 AI & LangGraph Backend",
        version="0.1.0",
        description=(
            "ChromaDB semantic store, NetworkX Concept DAG, and LangGraph "
            "Quiz Generator, Diagnostic, and Remediation Tutor agents."
        ),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(auth_router)
    app.include_router(sample_router)
    app.include_router(member1_router)
    app.include_router(member2_router)

    @app.get("/health", tags=["health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok", "service": "vyom-ai-member1"}

    return app


app = create_app()
