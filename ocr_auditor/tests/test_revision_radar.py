"""Unit tests for ocr_auditor.revision_radar and ocr_auditor.workspace_service."""

from datetime import datetime, timedelta, timezone

import cv2
import numpy as np

from ocr_auditor.revision_radar import RevisionRadar, RevisionRadarConfig, compute_decayed_mastery
from ocr_auditor.schemas import (
    ConceptMasteryRecord,
    IngestedChunk,
    SourceType,
    WorkspaceMode,
)
from ocr_auditor.workspace_service import handle_revision_plan, handle_workspace_upload


class FakeMasteryProvider:
    def __init__(self, records: list[ConceptMasteryRecord]):
        self.records = records

    def get_concept_mastery_records(self, workspace_id: str) -> list[ConceptMasteryRecord]:
        return self.records


class FakeRetriever:
    def __init__(self, chunks: list[IngestedChunk]):
        self.chunks = chunks

    def query_reference_chunks(
        self,
        workspace_id: str,
        query_text: str,
        source_types: list[SourceType] | None = None,
        top_k: int = 5,
    ) -> list[IngestedChunk]:
        matches = [
            c
            for c in self.chunks
            if c.workspace_id == workspace_id and query_text.lower() in c.text.lower()
        ]
        return (matches or self.chunks)[:top_k]


class FakeChunkWriter:
    def __init__(self):
        self.indexed: list[IngestedChunk] = []

    def index_chunks(self, workspace_id: str, chunks: list[IngestedChunk]) -> int:
        self.indexed.extend(chunks)
        return len(chunks)


class FakeGraphUpdater:
    def __init__(self):
        self.updated_count = 0

    def update_from_chunks(self, workspace_id: str, chunks: list[IngestedChunk]) -> list[str]:
        self.updated_count += len(chunks)
        return ["Chain Rule"]


class FakeMaterialPersistence:
    def __init__(self):
        self.saved = []

    def save_material_record(
        self, workspace_id, filename, source_type, extracted_preview, audit_report=None
    ):
        self.saved.append((workspace_id, filename, source_type, audit_report))


def test_forgetting_curve_decays_mastery_over_time():
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    cfg = RevisionRadarConfig(half_life_days=7.0)

    decayed, days = compute_decayed_mastery(1.0, now - timedelta(days=7), now, cfg)
    assert days == 7.0
    assert 0.49 <= decayed <= 0.51


def test_revision_radar_prioritizes_gaps_and_missing_prerequisites():
    now = datetime(2026, 12, 4, 12, 0, tzinfo=timezone.utc)
    records = [
        ConceptMasteryRecord(
            concept_id="c1",
            label="Chain Rule",
            mastery_score=0.25,
            status="gap",
            last_reviewed_at=now - timedelta(days=2),
            prerequisite_ids=[],
        ),
        ConceptMasteryRecord(
            concept_id="c2",
            label="Backpropagation",
            mastery_score=0.40,
            status="developing",
            last_reviewed_at=now - timedelta(days=10),
            prerequisite_ids=["c1"],
        ),
        ConceptMasteryRecord(
            concept_id="c3",
            label="Linear Algebra Basics",
            mastery_score=0.95,
            status="mastered",
            last_reviewed_at=now - timedelta(hours=6),
            prerequisite_ids=[],
        ),
    ]
    ref_chunks = [
        IngestedChunk(
            chunk_id="r1",
            workspace_id="ws-1",
            text="Chain Rule computes derivatives of composite functions.",
            source_type=SourceType.TEXTBOOK,
            filename="ml_book.pdf",
            page=12,
        ),
        IngestedChunk(
            chunk_id="r2",
            workspace_id="ws-1",
            text="Backpropagation applies Chain Rule layer by layer.",
            source_type=SourceType.TEXTBOOK,
            filename="ml_book.pdf",
            page=18,
        ),
    ]

    radar = RevisionRadar(
        mastery_provider=FakeMasteryProvider(records),
        retriever=FakeRetriever(ref_chunks),
        allow_env_gemini=False,
    )
    plan = radar.build_revision_plan("ws-1", now=now)

    assert plan.mode == WorkspaceMode.STEM
    assert len(plan.items) == 3
    # Backpropagation (high decay + weak prereq c1) and Chain Rule (gap) outrank Linear Algebra.
    assert plan.items[-1].label == "Linear Algebra Basics"
    backprop = next(item for item in plan.items if item.label == "Backpropagation")
    assert backprop.missing_prerequisites == ["Chain Rule"]
    assert backprop.citations[0].filename == "ml_book.pdf"
    assert "Review prerequisites first: Chain Rule" in backprop.study_guide


def test_revision_radar_handles_empty_mastery_records():
    plan = handle_revision_plan(
        workspace_id="ws-empty",
        mastery_provider=FakeMasteryProvider([]),
        retriever=FakeRetriever([]),
        allow_env_gemini=False,
    )
    assert plan.items == []
    assert any("no concept mastery records" in w.lower() for w in plan.warnings)


def test_workspace_upload_handler_wires_ingestion_indexing_and_persistence():
    writer = FakeChunkWriter()
    graph = FakeGraphUpdater()
    persistence = FakeMaterialPersistence()

    response = handle_workspace_upload(
        workspace_id="ws-1",
        file_bytes=b"Chain Rule is foundational for Backpropagation.",
        filename="chapter1.txt",
        source_type=SourceType.TEXTBOOK,
        chunk_writer=writer,
        graph_updater=graph,
        material_persistence=persistence,
        allow_env_gemini=False,
    )

    assert response.chunk_count == 1
    assert len(writer.indexed) == 1
    assert graph.updated_count == 1
    assert len(persistence.saved) == 1
    assert response.audit_report is None  # Only runs for handwritten notes


def test_workspace_upload_handwritten_image_runs_ocr_and_auditor():
    canvas = np.full((280, 900, 3), 255, dtype=np.uint8)
    cv2.putText(
        canvas,
        "Gradient Descent",
        (40, 150),
        cv2.FONT_HERSHEY_SIMPLEX,
        1.2,
        (0, 0, 0),
        2,
        cv2.LINE_AA,
    )
    ok, encoded = cv2.imencode(".png", canvas)
    assert ok

    class MockAuditLLM:
        def audit_notes(self, handwritten_text, reference_chunks, workspace_concepts, mode):
            return {
                "missing_concepts": [
                    {
                        "concept": "Learning Rate Scheduling",
                        "explanation": "Covered in textbook but omitted in note photo.",
                        "filename": "book.pdf",
                        "page": 44,
                    }
                ],
                "contradictions": [],
                "partially_covered_concepts": [],
                "summary": "1 missing concept found.",
            }

    ref = IngestedChunk(
        chunk_id="r1",
        workspace_id="ws-1",
        text="Gradient Descent and Learning Rate Scheduling.",
        source_type=SourceType.TEXTBOOK,
        filename="book.pdf",
        page=44,
    )
    writer = FakeChunkWriter()
    persistence = FakeMaterialPersistence()

    response = handle_workspace_upload(
        workspace_id="ws-1",
        file_bytes=encoded.tobytes(),
        filename="note_photo.png",
        chunk_writer=writer,
        retriever=FakeRetriever([ref]),
        material_persistence=persistence,
        audit_llm_client=MockAuditLLM(),
        allow_env_gemini=False,
    )

    assert response.source_type == SourceType.HANDWRITTEN_NOTES
    assert response.audit_report is not None
    assert len(response.audit_report.missing_concepts) == 1
    assert response.audit_report.missing_concepts[0].textbook_citation.page == 44
