"""Abstract interfaces (Protocols) for connecting Member 2 modules to team services.

These interfaces keep Member 2 decoupled from Member 1's ChromaDB/NetworkX code
and Member 4's SQLite code, while making unit testing with mocks straightforward.
"""

from typing import Any, Protocol, runtime_checkable

from ocr_auditor.schemas import (
    ConceptMasteryRecord,
    IngestedChunk,
    NoteAuditReport,
    SourceType,
    WorkspaceMode,
)


@runtime_checkable
class ReferenceChunkRetriever(Protocol):
    """Adapter interface for Member 1's ChromaDB vector store."""

    def query_reference_chunks(
        self,
        workspace_id: str,
        query_text: str,
        source_types: list[SourceType] | None = None,
        top_k: int = 5,
    ) -> list[IngestedChunk]:
        """Return the top matching textbook/slide chunks for a workspace."""
        ...


@runtime_checkable
class ConceptListProvider(Protocol):
    """Adapter interface for Member 1's NetworkX concept graph or Member 4's DB."""

    def get_workspace_concepts(self, workspace_id: str) -> list[str]:
        """Return known concept labels for the given workspace."""
        ...


@runtime_checkable
class WorkspaceContextProvider(Protocol):
    """Adapter interface for Member 4's SQLite workspace metadata."""

    def get_workspace_mode(self, workspace_id: str) -> WorkspaceMode:
        """Return the active study mode ('stem' or 'ielts') for a workspace."""
        ...


@runtime_checkable
class VisionOCRClient(Protocol):
    """Interface for optional multimodal Vision LLM OCR fallback and cleanup."""

    def extract_handwriting(
        self,
        image_bytes: bytes,
        mime_type: str = "image/png",
        tesseract_hint: str = "",
    ) -> dict[str, Any]:
        """Transcribe handwritten notes and formulas from an image.

        Expected return keys:
            - cleaned_text (str): Clean transcription of the image.
            - latex_expressions (list[str]): Any math formulas in LaTeX format.
            - warnings (list[str]): Optional quality or readability warnings.
        """
        ...


@runtime_checkable
class AuditLLMClient(Protocol):
    """Interface for LLM-based comparison of handwritten notes vs. reference chunks."""

    def audit_notes(
        self,
        handwritten_text: str,
        reference_chunks: list[IngestedChunk],
        workspace_concepts: list[str],
        mode: WorkspaceMode,
    ) -> dict[str, Any]:
        """Compare handwritten notes against grounded reference chunks.

        Expected return keys:
            - missing_concepts (list[dict])
            - contradictions (list[dict])
            - partially_covered_concepts (list[dict])
            - summary (str)
        """
        ...


@runtime_checkable
class ChunkIndexWriter(Protocol):
    """Adapter interface for writing ingested chunks into Member 1's ChromaDB."""

    def index_chunks(self, workspace_id: str, chunks: list[IngestedChunk]) -> int:
        """Persist chunks in ChromaDB and return the number of indexed chunks."""
        ...


@runtime_checkable
class ConceptGraphUpdater(Protocol):
    """Adapter interface for triggering Member 1's NetworkX concept graph update."""

    def update_from_chunks(
        self, workspace_id: str, chunks: list[IngestedChunk]
    ) -> list[str]:
        """Extract/update graph concepts from chunks and return concept labels."""
        ...


@runtime_checkable
class MasteryStateProvider(Protocol):
    """Adapter interface for reading mastery, prerequisites, and review timestamps."""

    def get_concept_mastery_records(
        self, workspace_id: str
    ) -> list[ConceptMasteryRecord]:
        """Return concept mastery and prerequisite metadata from Member 1/4 stores."""
        ...


@runtime_checkable
class StudyGuideLLMClient(Protocol):
    """Optional interface for synthesizing concise RAG study guides per concept."""

    def generate_study_guide(
        self,
        concept_label: str,
        missing_prerequisites: list[str],
        reference_chunks: list[IngestedChunk],
        mode: WorkspaceMode,
    ) -> str:
        """Return a grounded study summary citing the provided reference chunks."""
        ...


@runtime_checkable
class MaterialPersistenceProvider(Protocol):
    """Adapter interface for saving uploaded material metadata in Member 4's SQLite."""

    def save_material_record(
        self,
        workspace_id: str,
        filename: str,
        source_type: SourceType,
        extracted_preview: str,
        audit_report: NoteAuditReport | None = None,
    ) -> None:
        """Persist uploaded material metadata and optional audit report."""
        ...
