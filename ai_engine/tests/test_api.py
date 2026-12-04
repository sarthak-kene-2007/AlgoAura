"""FastAPI endpoint tests for Member 1's exclusive APIs."""

import uuid

from fastapi.testclient import TestClient

from ai_engine.main import create_app
from ai_engine.router import create_ai_services, get_ai_services
from ai_engine.schemas import IngestedChunk, SourceType


def _create_test_client() -> TestClient:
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
    return TestClient(app)


def test_health_and_member1_endpoints() -> None:
    client = _create_test_client()

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    # 1. GET /api/workspace/{id}/graph
    graph_res = client.get("/api/workspace/ws-api/graph")
    assert graph_res.status_code == 200
    graph_data = graph_res.json()
    assert graph_data["workspace_id"] == "ws-api"
    assert graph_data["is_dag"] is True
    assert 8 <= graph_data["concept_count"] <= 12

    # 2. POST /api/workspace/{id}/quiz/next
    next_res = client.post(
        "/api/workspace/ws-api/quiz/next",
        json={"question_type": "mcq", "difficulty": "Hard"},
    )
    assert next_res.status_code == 200
    next_data = next_res.json()
    question = next_data["question"]
    assert question["difficulty"] == "Hard"
    assert len(question["options"]) == 4

    # 3. POST /api/workspace/{id}/quiz/submit (correct answer)
    submit_res = client.post(
        "/api/workspace/ws-api/quiz/submit",
        json={
            "question_id": question["question_id"],
            "concept_id": question["concept_id"],
            "student_answer": question["correct_answer"],
        },
    )
    assert submit_res.status_code == 200
    submit_data = submit_res.json()
    assert submit_data["diagnostic"]["is_correct"] is True
    assert submit_data["remediation"] is None
    assert submit_data["updated_node"]["mastery_score"] > 0.0

    # 4. Unknown concept_id returns 404
    missing_res = client.post(
        "/api/workspace/ws-api/quiz/next",
        json={"concept_id": "nonexistent_concept"},
    )
    assert missing_res.status_code == 404
