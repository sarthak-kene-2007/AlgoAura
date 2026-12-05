"""Pydantic schemas and enums for Member 1 (VYOM AI – AI & LangGraph Lead).

Aligned with both Member 1's LangGraph/NetworkX/ChromaDB architecture and
Member 3's frontend TypeScript contracts (`frontend/src/types/vyom.ts`).
"""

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


MasteryStatusLiteral = Literal["gap", "developing", "mastered"]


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


AgentTraceEventType = Literal[
    "answer_evaluated",
    "mistake_classified",
    "missing_prerequisite_detected",
    "backtracking_initiated",
    "remediation_suggested",
    "difficulty_adjusted",
]


class SourceCitation(BaseModel):
    """Grounded citation pointing back to indexed study material in ChromaDB."""

    source_type: str = "textbook"
    filename: str = "reference_material"
    page: int = Field(default=1, ge=1)
    snippet: str = ""
    chunk_id: str = ""


class ConceptNode(BaseModel):
    """A single concept vertex in the workspace's NetworkX DAG."""

    id: str
    concept_id: str
    label: str
    status: MasteryStatusLiteral = "gap"
    state: MasteryState = MasteryState.GAP
    mastery_score: float = Field(default=0.0, ge=0.0, le=1.0)
    category: str = "Core Concept"
    prerequisite_ids: list[str] = Field(default_factory=list)
    dependent_ids: list[str] = Field(default_factory=list)
    source_references: list[SourceCitation] = Field(default_factory=list)
    learning_summary: str = ""
    description: str = ""
    last_reviewed_at: datetime | None = None
    attempts_count: int = Field(default=0, ge=0)
    correct_count: int = Field(default=0, ge=0)


class ConceptEdge(BaseModel):
    """Directed prerequisite edge: `source` (prerequisite) -> `target` (concept)."""

    id: str
    source: str
    target: str
    label: str = "prerequisite"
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


class QuizOption(BaseModel):
    """Structured MCQ option expected by Member 3's Quiz Arena UI."""

    id: str
    label: str
    text: str


class QuizQuestion(BaseModel):
    """Top-level response contract for POST /api/workspace/{id}/quiz/next."""

    question_id: str
    mode: QuestionType
    concept_id: str
    concept_name: str
    difficulty: Difficulty
    prompt: str
    hint: str | None = None
    options: list[QuizOption] | None = Field(
        default=None,
        description="Four structured choices for MCQ; null/omitted for Feynman.",
    )
    source_reference: SourceCitation | None = None


class QuizNextRequest(BaseModel):
    """Request contract for POST /api/workspace/{id}/quiz/next."""

    mode: QuestionType | None = Field(
        default=None,
        description="Frontend mode field ('mcq' or 'feynman').",
    )
    question_type: QuestionType | None = Field(
        default=None,
        description="Optional alias for mode.",
    )
    concept_id: str | None = Field(
        default=None,
        description="Target concept ID. If omitted, selects the highest-priority concept.",
    )
    difficulty: Difficulty | None = Field(
        default=None,
        description="Optional difficulty override; adapts from mastery if omitted.",
    )

    @property
    def resolved_mode(self) -> QuestionType:
        return self.mode or self.question_type or QuestionType.MCQ


class QuizSubmitRequest(BaseModel):
    """Request contract for POST /api/workspace/{id}/quiz/submit."""

    question_id: str
    concept_id: str
    mode: QuestionType | None = None
    question_type: QuestionType | None = None
    answer: str | None = None
    student_answer: str | None = None
    question_prompt: str = ""
    difficulty: Difficulty | None = None
    correct_answer: str = ""
    rubric_keywords: list[str] = Field(default_factory=list)
    options: list[QuizOption] = Field(default_factory=list)

    @property
    def resolved_mode(self) -> QuestionType:
        return self.mode or self.question_type or QuestionType.MCQ

    @property
    def resolved_answer(self) -> str:
        if self.answer is not None:
            return self.answer
        if self.student_answer is not None:
            return self.student_answer
        return ""


class AgentReasoningEvent(BaseModel):
    """Single step in the Live Agent Reasoning Trace panel."""

    id: str
    step_number: int = Field(ge=1)
    event_type: AgentTraceEventType
    title: str
    detail: str
    status: Literal["completed", "warning", "info", "success"]
    timestamp: str
    concept_label: str | None = None
    metadata: dict[str, str | int] = Field(default_factory=dict)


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

    # Member 3 Frontend QuizSubmissionResponse fields
    question_id: str
    is_correct: bool
    score: int = Field(ge=0, le=100)
    feedback: str
    explanation: str
    next_difficulty: Difficulty | None = None
    updated_mastery_score: float | None = Field(default=None, ge=0.0, le=1.0)
    citation: SourceCitation | None = None
    feynman_strengths: list[str] | None = None
    feynman_gaps: list[str] | None = None
    reasoning_trace: list[AgentReasoningEvent] = Field(default_factory=list)

    # Member 1 Diagnostic & Graph metadata
    workspace_id: str
    concept_id: str
    diagnostic: DiagnosticResult
    remediation: RemediationExplanation | None = None
    updated_node: ConceptNode


class AuthUser(BaseModel):
    """Authenticated user payload returned by /api/auth/register and /api/auth/login."""

    id: str
    user_id: str
    name: str
    email: str


class AuthRegisterRequest(BaseModel):
    """Request payload for POST /api/auth/register."""

    name: str = Field(min_length=1)
    email: str = Field(min_length=3)
    password: str = Field(min_length=4)


class AuthLoginRequest(BaseModel):
    """Request payload for POST /api/auth/login."""

    email: str = Field(min_length=3)
    password: str = Field(min_length=1)


class AuthResponse(BaseModel):
    """Response payload for POST /api/auth/register and POST /api/auth/login."""

    user: AuthUser
    access_token: str | None = None
    token_type: str = "bearer"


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
    correct_option_id: str
    correct_answer_text: str
    rubric_keywords: list[str]
    question_id: str
    question_prompt: str
    student_answer: str
    correct_answer: str
    diagnostic: dict[str, Any]
    remediation: dict[str, Any]
    reasoning_trace: list[dict[str, Any]]
    feynman_strengths: list[str]
    feynman_gaps: list[str]
    next_difficulty: str
    needs_remediation: bool
    remediation_concept_id: str
    remediation_concept_label: str
