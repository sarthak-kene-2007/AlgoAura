"""Unit tests for ocr_auditor.auditor using mocked teammate interfaces."""

from ocr_auditor.auditor import HandwrittenNoteAuditor
from ocr_auditor.schemas import IngestedChunk, SourceType, WorkspaceMode


class FakeRetriever:
    """Mock ChromaDB retriever owned by Member 1."""

    def __init__(self, chunks: list[IngestedChunk]):
        self.chunks = chunks

    def query_reference_chunks(
        self,
        workspace_id: str,
        query_text: str,
        source_types: list[SourceType] | None = None,
        top_k: int = 5,
    ) -> list[IngestedChunk]:
        allowed = set(source_types or [])
        hits = [
            c
            for c in self.chunks
            if c.workspace_id == workspace_id and (not allowed or c.source_type in allowed)
        ]
        return hits[:top_k]


class FakeConceptProvider:
    def get_workspace_concepts(self, workspace_id: str) -> list[str]:
        return ["Gradient Descent", "Learning Rate Scheduling", "Chain Rule"]


class FakeWorkspaceProvider:
    def __init__(self, mode: WorkspaceMode = WorkspaceMode.STEM):
        self.mode = mode

    def get_workspace_mode(self, workspace_id: str) -> WorkspaceMode:
        return self.mode


class FakeAuditLLM:
    def __init__(self, payload: dict):
        self.payload = payload
        self.called = False
        self.seen_mode = None

    def audit_notes(self, handwritten_text, reference_chunks, workspace_concepts, mode):
        self.called = True
        self.seen_mode = mode
        return self.payload


def _note_chunk(text: str) -> IngestedChunk:
    return IngestedChunk(
        chunk_id="note-1",
        workspace_id="ws-1",
        text=text,
        source_type=SourceType.HANDWRITTEN_NOTES,
        filename="my_notes.jpg",
        page=1,
        chunk_index=0,
    )


def _ref_chunk(
    chunk_id: str, filename: str, page: int, text: str, source_type: SourceType = SourceType.TEXTBOOK
) -> IngestedChunk:
    return IngestedChunk(
        chunk_id=chunk_id,
        workspace_id="ws-1",
        text=text,
        source_type=source_type,
        filename=filename,
        page=page,
        chunk_index=0,
    )


def test_auditor_detects_missing_contradiction_and_partial_with_citations():
    ref1 = _ref_chunk(
        "ref-1",
        "ml_textbook.pdf",
        44,
        "Learning Rate Scheduling decays eta over epochs to stabilize convergence.",
    )
    ref2 = _ref_chunk(
        "ref-2",
        "lecture_slides.pptx",
        12,
        "Gradient Descent moves opposite the gradient: w = w - eta * grad(L).",
        source_type=SourceType.SLIDES,
    )

    llm_payload = {
        "missing_concepts": [
            {
                "concept": "Learning Rate Scheduling",
                "severity": "high",
                "explanation": "Textbook explains decaying eta over epochs, which is absent from your notes.",
                "filename": "ml_textbook.pdf",
                "page": 44,
                "snippet": "Learning Rate Scheduling decays eta over epochs",
            }
        ],
        "contradictions": [
            {
                "concept": "Gradient Descent",
                "note_evidence": "Notes write w = w + eta * grad(L)",
                "explanation": "Adding the gradient performs gradient ascent rather than descent.",
                "severity": "high",
                "filename": "lecture_slides.pptx",
                "page": 12,
                "snippet": "w = w - eta * grad(L)",
            }
        ],
        "partially_covered_concepts": [
            {
                "concept": "Chain Rule",
                "note_evidence": "Mentions Chain Rule for output layer only",
                "missing_details": "Does not show propagation across hidden layers.",
                "filename": "ml_textbook.pdf",
                "page": 44,
            }
        ],
        "summary": "1 missing concept, 1 sign error, and 1 partial concept detected.",
    }

    auditor = HandwrittenNoteAuditor(
        retriever=FakeRetriever([ref1, ref2]),
        llm_client=FakeAuditLLM(llm_payload),
        concept_provider=FakeConceptProvider(),
        workspace_provider=FakeWorkspaceProvider(WorkspaceMode.STEM),
        allow_env_gemini=False,
    )

    report = auditor.audit(
        "ws-1",
        [_note_chunk("Gradient Descent: w = w + eta * grad(L). Chain Rule applies to output layer.")],
    )

    assert len(report.missing_concepts) == 1
    assert report.missing_concepts[0].concept == "Learning Rate Scheduling"
    assert report.missing_concepts[0].textbook_citation is not None
    assert report.missing_concepts[0].textbook_citation.filename == "ml_textbook.pdf"
    assert report.missing_concepts[0].textbook_citation.page == 44

    assert len(report.contradictions) == 1
    assert "w + eta" in report.contradictions[0].note_evidence
    assert report.contradictions[0].textbook_citation.filename == "lecture_slides.pptx"
    assert report.contradictions[0].textbook_citation.page == 12

    assert len(report.partially_covered_concepts) == 1
    assert report.partially_covered_concepts[0].concept == "Chain Rule"


def test_auditor_never_invents_findings_when_reference_material_missing():
    fake_llm = FakeAuditLLM({"missing_concepts": [{"concept": "ShouldNotRun"}]})
    auditor = HandwrittenNoteAuditor(
        retriever=FakeRetriever([]),
        llm_client=fake_llm,
        allow_env_gemini=False,
    )

    report = auditor.audit("ws-1", [_note_chunk("Backpropagation uses chain rule.")])

    assert fake_llm.called is False
    assert report.missing_concepts == []
    assert report.contradictions == []
    assert report.partially_covered_concepts == []
    assert any("no textbook or slide reference chunks" in w.lower() for w in report.warnings)


def test_auditor_skips_empty_handwritten_notes():
    fake_llm = FakeAuditLLM({})
    auditor = HandwrittenNoteAuditor(
        retriever=FakeRetriever([_ref_chunk("r1", "book.pdf", 1, "text")]),
        llm_client=fake_llm,
        allow_env_gemini=False,
    )

    report = auditor.audit("ws-1", [_note_chunk("   ")])
    assert fake_llm.called is False
    assert any("empty" in w.lower() or "no readable text" in w.lower() for w in report.warnings)


def test_auditor_handles_missing_api_key_gracefully(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    auditor = HandwrittenNoteAuditor(
        retriever=FakeRetriever([_ref_chunk("r1", "book.pdf", 1, "Chain rule definition.")]),
        llm_client=None,
        allow_env_gemini=True,
    )

    report = auditor.audit("ws-1", [_note_chunk("Chain rule notes.")])
    assert report.missing_concepts == []
    assert any("GEMINI_API_KEY" in w for w in report.warnings)


def test_auditor_handles_non_numeric_page_and_non_dict_llm_output():
    ref = _ref_chunk("r1", "ml_book.pdf", 44, "Chain Rule formula.")
    bad_page_payload = {
        "missing_concepts": [
            {
                "concept": "Chain Rule",
                "explanation": "Omitted from notes.",
                "filename": "ml_book.pdf",
                "page": "p. 44",
            }
        ]
    }
    auditor = HandwrittenNoteAuditor(
        retriever=FakeRetriever([ref]),
        llm_client=FakeAuditLLM(bad_page_payload),
        allow_env_gemini=False,
    )
    report = auditor.audit("ws-1", [_note_chunk("Gradient descent notes.")])
    assert len(report.missing_concepts) == 1
    assert report.missing_concepts[0].textbook_citation is not None
    assert report.missing_concepts[0].textbook_citation.page == 44

    list_auditor = HandwrittenNoteAuditor(
        retriever=FakeRetriever([ref]),
        llm_client=FakeAuditLLM(["unexpected list"]),  # type: ignore[arg-type]
        allow_env_gemini=False,
    )
    list_report = list_auditor.audit("ws-1", [_note_chunk("Gradient descent notes.")])
    assert list_report.missing_concepts == []
    assert any("unexpected non-object" in w.lower() for w in list_report.warnings)
