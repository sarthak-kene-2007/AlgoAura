"""FastAPI endpoint tests matching Member 3's workspaceClient.ts contracts."""

import uuid

from fastapi.testclient import TestClient

from ai_engine.auth import AuthService, get_auth_service
from ai_engine.main import create_app
from ai_engine.router import create_ai_services, get_ai_services
from ai_engine.schemas import IngestedChunk, SourceType


def _create_test_client() -> tuple[TestClient, object]:
    app = create_app()
    services = create_ai_services(
        collection_name=f"test_api_{uuid.uuid4().hex[:8]}",
        use_gemini_if_configured=False,
    )
    services.vector_store.index_chunks(
        "ws-api",
        [
            IngestedChunk(
                chunk_id="api-c1",
                workspace_id="ws-api",
                text=(
                    "# Vectors\nVectors have magnitude and direction.\n"
                    "# Dot Product\nDot product measures projection between vectors.\n"
                    "# Matrix Multiplication\nCombines linear transformations.\n"
                    "# Eigenvalues\nScalars associated with invariant eigenvectors.\n"
                ),
                source_type=SourceType.SLIDES,
                filename="linear_algebra.pptx",
                page=2,
            )
        ],
    )
    app.dependency_overrides[get_ai_services] = lambda: services
    auth_service = AuthService(secret_key="test-secret")
    app.dependency_overrides[get_auth_service] = lambda: auth_service
    return TestClient(app), services


def test_health_and_frontend_aligned_endpoints() -> None:
    client, services = _create_test_client()

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 1. GET /api/workspace/{id}/graph (KnowledgeGraphResponse)
    graph_res = client.get("/api/workspace/ws-api/graph")
    assert graph_res.status_code == 200
    graph_data = graph_res.json()
    assert graph_data["workspace_id"] == "ws-api"
    assert graph_data["is_dag"] is True
    assert 8 <= len(graph_data["nodes"]) <= 12
    first_node = graph_data["nodes"][0]
    assert "id" in first_node
    assert first_node["status"] in {"gap", "developing", "mastered"}
    assert "learning_summary" in first_node
    assert len(first_node["source_references"]) >= 1
    assert graph_data["edges"][0]["id"].startswith("e-")

    # 2. POST /api/workspace/{id}/quiz/next (matches workspaceClient.ts payload & flat QuizQuestion)
    next_res = client.post(
        "/api/workspace/ws-api/quiz/next",
        json={"mode": "mcq", "concept_id": first_node["id"]},
    )
    assert next_res.status_code == 200
    question = next_res.json()
    assert question["question_id"].startswith("q_")
    assert question["mode"] == "mcq"
    assert question["concept_name"] == first_node["label"]
    assert question["difficulty"] in {"Easy", "Medium", "Hard"}
    assert len(question["options"]) == 4
    assert {"id", "label", "text"} <= set(question["options"][0].keys())
    assert question["source_reference"]["filename"] == "linear_algebra.pptx"

    # 3. POST /api/workspace/{id}/quiz/submit (matches workspaceClient.ts payload & QuizSubmissionResponse)
    correct_id = services.orchestrator.get_correct_answer(question["question_id"])
    submit_res = client.post(
        "/api/workspace/ws-api/quiz/submit",
        json={
            "question_id": question["question_id"],
            "concept_id": question["concept_id"],
            "mode": question["mode"],
            "answer": correct_id,
        },
    )
    assert submit_res.status_code == 200
    submit_data = submit_res.json()
    assert submit_data["question_id"] == question["question_id"]
    assert submit_data["is_correct"] is True
    assert submit_data["score"] == 100
    assert isinstance(submit_data["feedback"], str)
    assert isinstance(submit_data["explanation"], str)
    assert submit_data["updated_mastery_score"] > 0.0
    assert len(submit_data["reasoning_trace"]) >= 2

    # 4. Unknown concept_id returns 404
    missing_res = client.post(
        "/api/workspace/ws-api/quiz/next",
        json={"mode": "feynman", "concept_id": "nonexistent_concept"},
    )
    assert missing_res.status_code == 404


def test_auth_register_and_login_endpoints() -> None:
    client, _ = _create_test_client()

    reg_res = client.post(
        "/api/auth/register",
        json={
            "name": "Aarav Sharma",
            "email": "aarav@vyom.ai",
            "password": "secret-password",
        },
    )
    assert reg_res.status_code == 200
    reg_data = reg_res.json()
    assert reg_data["user"]["name"] == "Aarav Sharma"
    assert reg_data["user"]["email"] == "aarav@vyom.ai"
    assert reg_data["user"]["id"].startswith("usr_")
    assert reg_data["user"]["user_id"] == reg_data["user"]["id"]
    assert isinstance(reg_data["access_token"], str) and len(reg_data["access_token"]) > 10

    # Duplicate email returns 409
    dup_res = client.post(
        "/api/auth/register",
        json={
            "name": "Aarav Duplicate",
            "email": "aarav@vyom.ai",
            "password": "secret-password",
        },
    )
    assert dup_res.status_code == 409

    # Valid login succeeds
    login_res = client.post(
        "/api/auth/login",
        json={"email": "aarav@vyom.ai", "password": "secret-password"},
    )
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert login_data["user"]["id"] == reg_data["user"]["id"]
    assert login_data["access_token"]

    # Wrong password returns 401
    bad_res = client.post(
        "/api/auth/login",
        json={"email": "aarav@vyom.ai", "password": "wrong-password"},
    )
    assert bad_res.status_code == 401
