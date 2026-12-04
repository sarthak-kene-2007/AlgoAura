"""End-to-end integration tests connecting FastAPI, Member 1 AI Engine, and Member 2 OCR/Auditor."""

import uuid

import cv2
import numpy as np
import pymupdf
from fastapi.testclient import TestClient

from ai_engine.main import create_app
from ai_engine.router import create_ai_services, get_ai_services
from ocr_auditor.schemas import SourceType


def _make_textbook_pdf_bytes() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        (
            "# Chain Rule\n"
            "The chain rule differentiates composite functions.\n"
            "# Partial Derivatives\n"
            "Partial derivatives measure change with respect to one variable.\n"
            "# Backpropagation\n"
            "Backpropagation applies the chain rule across neural network layers.\n"
            "# Gradient Descent\n"
            "Gradient descent updates weights opposite the loss gradient.\n"
            "# Learning Rate Scheduling\n"
            "Learning rate scheduling decays step size across epochs.\n"
        ),
        fontsize=11,
    )
    raw = doc.tobytes()
    doc.close()
    return raw


def _make_handwritten_png_bytes(text: str) -> bytes:
    canvas = np.full((260, 900, 3), 255, dtype=np.uint8)
    cv2.putText(
        canvas, text, (40, 140), cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 0), 2, cv2.LINE_AA
    )
    ok, encoded = cv2.imencode(".png", canvas)
    assert ok
    return encoded.tobytes()


def _create_integrated_client() -> tuple[TestClient, object]:
    app = create_app()
    services = create_ai_services(
        collection_name=f"test_e2e_{uuid.uuid4().hex[:8]}",
        use_gemini_if_configured=False,
    )
    app.dependency_overrides[get_ai_services] = lambda: services
    return TestClient(app), services


def test_upload_textbook_handwritten_notes_and_revision_plan_end_to_end(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    client, services = _create_integrated_client()
    ws_id = "ws-e2e"

    # 1. Upload a textbook PDF -> ingests, indexes in ChromaDB, and builds Concept DAG
    pdf_bytes = _make_textbook_pdf_bytes()
    pdf_res = client.post(
        f"/api/workspace/{ws_id}/upload",
        files={"file": ("ml_textbook.pdf", pdf_bytes, "application/pdf")},
        data={"source_type": SourceType.TEXTBOOK.value},
    )
    assert pdf_res.status_code == 200
    pdf_json = pdf_res.json()
    assert pdf_json["workspace_id"] == ws_id
    assert pdf_json["source_type"] == "textbook"
    assert pdf_json["chunk_count"] >= 1
    assert pdf_json["ocr_result"] is None
    assert "Chain Rule" in pdf_json["extracted_preview"]

    graph_before = client.get(f"/api/workspace/{ws_id}/graph").json()
    labels_before = {node["label"] for node in graph_before["nodes"]}
    assert "Chain Rule" in labels_before

    # 2. Upload a handwritten note PNG -> runs real preprocessing + Tesseract OCR,
    #    returns ocr_result for Member 3 UI, and preserves textbook Concept DAG
    png_bytes = _make_handwritten_png_bytes("Gradient Descent")
    note_res = client.post(
        f"/api/workspace/{ws_id}/upload",
        files={"file": ("student_note.png", png_bytes, "image/png")},
        data={"source_type": SourceType.HANDWRITTEN_NOTES.value},
    )
    assert note_res.status_code == 200
    note_json = note_res.json()
    assert note_json["source_type"] == "handwritten_notes"
    assert note_json["ocr_result"] is not None
    assert note_json["ocr_result"]["is_empty"] is False
    assert note_json["audit_report"] is not None
    # No GEMINI_API_KEY in offline test -> clear warning without invented findings
    assert note_json["audit_report"]["missing_concepts"] == []
    assert any("GEMINI_API_KEY" in w for w in note_json["warnings"])

    graph_after = client.get(f"/api/workspace/{ws_id}/graph").json()
    labels_after = {node["label"] for node in graph_after["nodes"]}
    assert labels_after == labels_before

    # 3. GET /api/workspace/{id}/revision-plan -> reads ConceptGraphManager & ChromaDB
    rev_res = client.get(f"/api/workspace/{ws_id}/revision-plan")
    assert rev_res.status_code == 200
    rev_json = rev_res.json()
    assert rev_json["workspace_id"] == ws_id
    assert rev_json["mode"] == "stem"
    assert len(rev_json["items"]) >= 1
    first_item = rev_json["items"][0]
    assert first_item["priority_score"] > 0
    assert len(first_item["citations"]) >= 1
    assert first_item["citations"][0]["filename"] == "ml_textbook.pdf"
    assert "ml_textbook.pdf" in first_item["study_guide"]

    # 4. Invalid source_type or unsupported file returns HTTP 400
    bad_source = client.post(
        f"/api/workspace/{ws_id}/upload",
        files={"file": ("notes.txt", b"hello", "text/plain")},
        data={"source_type": "invalid_type"},
    )
    assert bad_source.status_code == 400

    bad_ext = client.post(
        f"/api/workspace/{ws_id}/upload",
        files={"file": ("archive.zip", b"123", "application/zip")},
    )
    assert bad_ext.status_code == 400
