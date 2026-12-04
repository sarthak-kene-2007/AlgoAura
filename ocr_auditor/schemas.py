"""Pydantic data models shared across Member 2's OCR, ingestion, and auditing modules."""

from datetime import datetime
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    """Identifies where a study document or chunk originated."""

    TEXTBOOK = "textbook"
    SLIDES = "slides"
    TYPED_NOTES = "typed_notes"
    HANDWRITTEN_NOTES = "handwritten_notes"


class WorkspaceMode(str, Enum):
    """Study mode selected for a workspace (owned by Member 4's workspace settings)."""

    STEM = "stem"
    IELTS = "ielts"


class PreprocessResult(BaseModel):
    """Output of handwritten image preprocessing and basic quality checks."""

    processed_image_bytes: bytes = Field(
        default=b"",
        description="Normalized grayscale/thresholded PNG image bytes ready for OCR.",
    )
    width: int = Field(default=0, ge=0)
    height: int = Field(default=0, ge=0)
    blur_score: float = Field(
        default=0.0,
        ge=0.0,
        description="Laplacian variance score; lower values mean a blurrier image.",
    )
    is_blurry: bool = Field(
        default=False,
        description="True when blur_score falls below the configured sharpness threshold.",
    )
    is_blank: bool = Field(
        default=False,
        description="True when the image appears nearly empty or uniform.",
    )
    warnings: list[str] = Field(default_factory=list)


class OCRResult(BaseModel):
    """Output of the 2-stage Tesseract + optional Gemini Vision OCR pipeline."""

    raw_text: str = Field(default="", description="Unmodified text from Stage 1 OCR.")
    cleaned_text: str = Field(
        default="",
        description="Cleaned OCR text with corrected formatting and math notation.",
    )
    latex_expressions: list[str] = Field(
        default_factory=list,
        description="Extracted LaTeX math expressions found in the notes.",
    )
    confidence_score: float = Field(
        default=0.0,
        ge=0.0,
        le=100.0,
        description="Average Tesseract word confidence (0-100).",
    )
    engine_used: Literal["tesseract", "vision_llm", "hybrid", "none"] = "none"
    is_empty: bool = Field(
        default=True,
        description="True when no usable text could be extracted.",
    )
    warnings: list[str] = Field(default_factory=list)


class IngestedChunk(BaseModel):
    """A single chunk of extracted text with provenance metadata for RAG and citations."""

    chunk_id: str
    workspace_id: str
    text: str
    source_type: SourceType
    filename: str
    page: int = Field(default=1, ge=1, description="1-based page or slide number.")
    chunk_index: int = Field(default=0, ge=0)
    concept_id: str | None = Field(
        default=None,
        description="Optional concept ID linked later by Member 1's graph builder.",
    )
    metadata: dict[str, Any] = Field(default_factory=dict)


class IngestionResult(BaseModel):
    """Complete output returned after parsing and chunking a study file."""

    workspace_id: str
    filename: str
    file_type: str
    source_type: SourceType
    chunks: list[IngestedChunk] = Field(default_factory=list)
    extracted_preview: str = Field(
        default="",
        description="Short readable preview of the extracted content.",
    )
    ocr_result: OCRResult | None = Field(
        default=None,
        description="Included when OCR was used (images or scanned PDF pages).",
    )
    warnings: list[str] = Field(default_factory=list)


class Citation(BaseModel):
    """Points a finding back to an exact textbook page or lecture slide."""

    source_type: SourceType
    filename: str
    page: int = Field(ge=1)
    snippet: str


class MissingConcept(BaseModel):
    """A concept covered in textbook/slides that is missing from the student's notes."""

    concept: str
    note_evidence: str = Field(
        default="Not mentioned in student handwritten notes.",
        description="Observation from the student's notes showing the omission.",
    )
    severity: Literal["high", "medium", "low"] = "medium"
    explanation: str
    textbook_citation: Citation | None = None


class Contradiction(BaseModel):
    """A statement in the student's notes that contradicts the reference material."""

    concept: str
    note_evidence: str
    explanation: str
    severity: Literal["high", "medium", "low"] = "high"
    textbook_citation: Citation | None = None


class PartiallyCoveredConcept(BaseModel):
    """A concept mentioned in the student's notes that is incomplete or lacks key details."""

    concept: str
    note_evidence: str
    missing_details: str
    explanation: str = ""
    textbook_citation: Citation | None = None


class NoteAuditReport(BaseModel):
    """Structured comparison between student handwritten notes and reference materials."""

    workspace_id: str
    missing_concepts: list[MissingConcept] = Field(default_factory=list)
    contradictions: list[Contradiction] = Field(default_factory=list)
    partially_covered_concepts: list[PartiallyCoveredConcept] = Field(
        default_factory=list
    )
    summary: str = ""
    warnings: list[str] = Field(default_factory=list)


class ConceptMasteryRecord(BaseModel):
    """Mastery & prerequisite snapshot provided by Member 1 / Member 4 adapters."""

    concept_id: str
    label: str
    mastery_score: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Normalized mastery score between 0.0 and 1.0.",
    )
    status: Literal["gap", "developing", "mastered"] = "developing"
    last_reviewed_at: datetime | None = Field(
        default=None,
        description="Timestamp of the student's most recent attempt or review.",
    )
    prerequisite_ids: list[str] = Field(
        default_factory=list,
        description="Upstream prerequisite concept IDs from Member 1's NetworkX DAG.",
    )


class RevisionPlanItem(BaseModel):
    """A prioritized concept in the student's forgetting-curve revision plan."""

    concept_id: str
    label: str
    priority_score: float = Field(
        ge=0.0,
        description="Urgency score combining mastery deficit, decay, and prerequisites.",
    )
    decayed_mastery: float = Field(ge=0.0, le=1.0)
    status: Literal["gap", "developing", "mastered"]
    missing_prerequisites: list[str] = Field(default_factory=list)
    days_since_review: float | None = None
    study_guide: str = ""
    citations: list[Citation] = Field(default_factory=list)


class RevisionPlanResponse(BaseModel):
    """Output contract for GET /api/workspace/{id}/revision-plan."""

    workspace_id: str
    mode: WorkspaceMode = WorkspaceMode.STEM
    items: list[RevisionPlanItem] = Field(default_factory=list)
    summary: str = ""
    warnings: list[str] = Field(default_factory=list)


class WorkspaceUploadResponse(BaseModel):
    """Output contract for POST /api/workspace/{id}/upload."""

    workspace_id: str
    filename: str
    source_type: SourceType
    extracted_preview: str = ""
    chunk_count: int = 0
    ocr_result: OCRResult | None = None
    audit_report: NoteAuditReport | None = None
    warnings: list[str] = Field(default_factory=list)
