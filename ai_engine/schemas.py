"""Pydantic schemas and enums for Member 1 (VYOM AI – AI & LangGraph Lead)."""

from datetime import datetime
from enum import Enum
from typing import Any, Literal, TypedDict

from pydantic import BaseModel, Field

try:
    from ocr_auditor.schemas import (
        ConceptMasteryRecord,
        IngestedChunk,
        SourceType,
    )
except ImportError:

    class SourceType(str, Enum):
        """Identifies where a study document or chunk originated."""

        TEXTBOOK = "textbook"
        SLIDES = "slides"
        TYPED_NOTES = "typed_notes"
        HANDWRITTEN_NOTES = "handwritten_notes"

    class IngestedChunk(BaseModel):
        """Standalone chunk model matching Member 2's IngestedChunk contract."""

        chunk_id: str
        workspace_id: str
        text: str
        source_type: SourceType = SourceType.TEXTBOOK
        filename: str
        page: int = Field(default=1, ge=1)
        chunk_index: int = Field(default=0, ge=0)
        concept_id: str | None = None
        metadata: dict[str, Any] = Field(default_factory=dict)

    class ConceptMasteryRecord(BaseModel):
        """Standalone mastery snapshot matching Member 2's ConceptMasteryRecord contract."""

        concept_id: str
        label: str
        mastery_score: float = Field(default=0.0, ge=0.0, le=1.0)
        status: Literal["gap", "developing", "mastered"] = "developing"
        last_reviewed_at: datetime | None = None
        prerequisite_ids: list[str] = Field(default_factory=list)


def coerce_ingested_chunk(raw_chunk: Any) -> IngestedChunk:
    """Convert a dict, ai_engine.IngestedChunk, or ocr_auditor.IngestedChunk safely."""
    if isinstance(raw_chunk, IngestedChunk):
        return raw_chunk
    if hasattr(raw_chunk, "model_dump"):
        return IngestedChunk.model_validate(raw_chunk.model_dump())
    return IngestedChunk.model_validate(raw_chunk)


class MasteryState(str, Enum):
    """Mastery classification for a concept node in the knowledge DAG."""

    GAP = "GAP"
    DEVELOPING = "DEVELOPING"
    MASTERED = "MASTERED"


class Difficulty(str, Enum):
    """Supported difficulty levels for generated questions."""

    EASY = "Easy"
    MEDIUM = "Medium"
    HARD = "Hard"


class QuestionType(str, Enum):
    """Supported quiz question formats."""

    MCQ = "mcq"
    FEYNMAN = "feynman"


class MistakeType(str, Enum):
    """Diagnostic classification of an incorrect or incomplete student answer."""

    NONE = "None"
    MISSING_PREREQUISITE = "Missing Prerequisite"
    CONCEPTUAL_MISCONCEPTION = "Conceptual Misconception"
    CARELESS_SLIP = "Careless Slip"


class ConceptNode(BaseModel):
    """A single concept vertex in the workspace's NetworkX DAG."""

    concept_id: str
    label: str
    description: str = ""
    mastery_score: float = Field(default=0.0, ge=0.0, le=1.0)
    state: MasteryState = MasteryState.GAP
    prerequisite_ids: list[str] = Field(default_factory=list)
    dependent_ids: list[str] = Field(default_factory=list)
    last_reviewed_at: datetime | None = None
    attempts_count: int = Field(default=0, ge=0)
    correct_count: int = Field(default=0, ge=0)


class ConceptEdge(BaseModel):
    """Directed prerequisite edge: `source` (prerequisite) -> `target` (concept)."""

    source: str
    target: str
    relation: str = "prerequisite"


class GraphResponse(BaseModel):
    """Response contract for GET /api/workspace/{id}/graph."""

    workspace_id: str
    nodes: list[ConceptNode] = Field(default_factory=list)
    edges: list[ConceptEdge] = Field(default_factory=list)
    concept_count: int = Field(default=0, ge=0)
    is_dag: bool = True
    summary: dict[str, int] = Field(
        default_factory=lambda: {"GAP": 0, "DEVELOPING": 0, "MASTERED": 0}
    )


class SourceCitation(BaseModel):
    """Grounded citation pointing back to indexed study material in ChromaDB."""

    chunk_id: str = ""
    source_type: str = "textbook"
    filename: str = "reference_material"
    page: int = Field(default=1, ge=1)
    snippet: str = ""


class QuizQuestion(BaseModel):
    """Generated MCQ or Feynman-style question tied to a concept node."""

    question_id: str
    workspace_id: str
    concept_id: str
    concept_label: str
    question_type: QuestionType
    difficulty: Difficulty
    prompt: str
    options: list[str] = Field(
        default_factory=list,
        description="Four answer choices for MCQ; empty list for Feynman questions.",
    )
    correct_answer: str = Field(
        default="",
        description="Expected answer or key rubric points used by Diagnostic Agent.",
    )
    rubric_keywords: list[str] = Field(default_factory=list)
    prerequisite_ids: list[str] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)


class QuizNextRequest(BaseModel):
    """Request contract for POST /api/workspace/{id}/quiz/next."""

    concept_id: str | None = Field(
        default=None,
        description="Target concept ID. If omitted, selects the highest-priority concept.",
    )
    question_type: QuestionType = QuestionType.MCQ
    difficulty: Difficulty = Difficulty.MEDIUM


class QuizNextResponse(BaseModel):
    """Response contract for POST /api/workspace/{id}/quiz/next."""

    workspace_id: str
    question: QuizQuestion
    selected_reason: str = ""


class QuizSubmitRequest(BaseModel):
    """Request contract for POST /api/workspace/{id}/quiz/submit."""

    question_id: str
    concept_id: str
    student_answer: str
    question_prompt: str = ""
    question_type: QuestionType = QuestionType.MCQ
    difficulty: Difficulty = Difficulty.MEDIUM
    correct_answer: str = ""
    rubric_keywords: list[str] = Field(default_factory=list)


class RemediationExplanation(BaseModel):
    """Source-grounded tutoring produced by the Remediation Tutor Agent."""

    target_concept_id: str
    target_concept_label: str
    simple_explanation: str
    key_takeaways: list[str] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)


class DiagnosticResult(BaseModel):
    """Evaluation returned by the Diagnostic Agent."""

    is_correct: bool
    score: float = Field(ge=0.0, le=1.0)
    mistake_type: MistakeType = MistakeType.NONE
    feedback: str
    prerequisite_gaps: list[str] = Field(default_factory=list)
    backtrack_triggered: bool = False
    recommended_concept_id: str | None = None
    recommended_concept_label: str | None = None
    previous_mastery_score: float = Field(ge=0.0, le=1.0)
    updated_mastery_score: float = Field(ge=0.0, le=1.0)
    updated_state: MasteryState


class QuizSubmitResponse(BaseModel):
    """Response contract for POST /api/workspace/{id}/quiz/submit."""

    workspace_id: str
    question_id: str
    concept_id: str
    diagnostic: DiagnosticResult
    remediation: RemediationExplanation | None = None
    updated_node: ConceptNode


class VyomAgentState(TypedDict, total=False):
    """Shared state dictionary passed between LangGraph agents."""

    task: Literal["generate_quiz", "evaluate_and_remediate"]
    workspace_id: str
    concept_id: str
    concept_label: str
    concept_description: str
    prerequisite_ids: list[str]
    prerequisite_labels: list[str]
    question_type: str
    difficulty: str
    retrieved_chunks: list[dict[str, Any]]
    question: dict[str, Any]
    question_id: str
    question_prompt: str
    student_answer: str
    correct_answer: str
    rubric_keywords: list[str]
    diagnostic: dict[str, Any]
    remediation: dict[str, Any]
    needs_remediation: bool
    remediation_concept_id: str
    remediation_concept_label: str
