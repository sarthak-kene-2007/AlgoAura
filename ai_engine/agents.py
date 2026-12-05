"""LangGraph Multi-Agent System for VYOM AI (Member 1).

Implements three coordinated agents inside a LangGraph `StateGraph`:
1. Quiz Generator Agent: MCQs & Feynman-style questions at Easy/Medium/Hard difficulty.
2. Diagnostic Agent: Evaluates answers, classifies mistakes (Missing Prerequisite,
   Conceptual Misconception, Careless Slip), updates mastery scores, triggers
   prerequisite backtracking, and emits Live Agent Reasoning Trace events.
3. Remediation Tutor Agent: Retrieves grounded material from ChromaDB and explains
   weak concepts in simple language with source citations.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from langgraph.graph import END, START, StateGraph

from ai_engine.concept_graph import ConceptGraphManager
from ai_engine.schemas import (
    AgentReasoningEvent,
    ConceptNode,
    DiagnosticResult,
    Difficulty,
    IngestedChunk,
    MasteryState,
    MistakeType,
    QuestionType,
    QuizOption,
    QuizQuestion,
    QuizSubmitResponse,
    RemediationExplanation,
    SourceCitation,
    SourceType,
    VyomAgentState,
)
from ai_engine.vector_store import ChromaVectorStore


class AgentLLMClient(Protocol):
    """Optional LLM interface for quiz generation, evaluation, and tutoring."""

    def generate_json(self, prompt: str) -> dict[str, Any]:
        """Execute a prompt and parse a JSON object response."""
        ...


class GeminiAgentLLMClient:
    """Optional Google Gemini client backed by GEMINI_API_KEY."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._api_key = (api_key or os.getenv("GEMINI_API_KEY", "")).strip()
        self._model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    def generate_json(self, prompt: str) -> dict[str, Any]:
        if not self._api_key:
            return {}
        from google import genai  # type: ignore

        client = genai.Client(api_key=self._api_key)
        response = client.models.generate_content(model=self._model, contents=prompt)
        raw = (response.text or "").strip()
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            return {}
        return json.loads(match.group(0))


@dataclass
class StoredQuizItem:
    """Server-side answer key & rubric retained for grading submissions."""

    question: QuizQuestion
    correct_option_id: str
    correct_answer_text: str
    rubric_keywords: list[str]


def _chunks_to_citations(chunks: list[IngestedChunk]) -> list[SourceCitation]:
    citations: list[SourceCitation] = []
    for chunk in chunks[:3]:
        snippet = re.sub(r"\s+", " ", chunk.text.strip())[:220]
        citations.append(
            SourceCitation(
                chunk_id=chunk.chunk_id,
                source_type=chunk.source_type.value
                if isinstance(chunk.source_type, SourceType)
                else str(chunk.source_type),
                filename=chunk.filename,
                page=chunk.page,
                snippet=snippet,
            )
        )
    return citations


def _extract_keywords(text: str, label: str) -> list[str]:
    tokens = re.findall(r"[a-zA-Z]{4,}", f"{label} {text}".lower())
    stop = {
        "that", "this", "with", "from", "have", "which", "their", "about",
        "concept", "learning", "covering", "explain", "simple", "words",
    }
    ordered: list[str] = []
    for tok in tokens:
        if tok not in stop and tok not in ordered:
            ordered.append(tok)
    return ordered[:6] or [w.lower() for w in label.split() if len(w) >= 3][:4]


def _now_hhmmss() -> str:
    return datetime.now().strftime("%H:%M:%S")


def _adaptive_difficulty(mastery_score: float) -> Difficulty:
    if mastery_score < 0.45:
        return Difficulty.EASY
    if mastery_score < 0.80:
        return Difficulty.MEDIUM
    return Difficulty.HARD


def _step_difficulty(current: Difficulty, is_correct: bool, mastery_score: float) -> Difficulty:
    if is_correct:
        if current == Difficulty.EASY:
            return Difficulty.MEDIUM if mastery_score < 0.75 else Difficulty.HARD
        return Difficulty.HARD
    if current == Difficulty.HARD:
        return Difficulty.MEDIUM
    return Difficulty.EASY


class VyomAgentOrchestrator:
    """LangGraph StateGraph orchestrating Quiz Generator, Diagnostic, and Remediation agents."""

    def __init__(
        self,
        vector_store: ChromaVectorStore,
        graph_manager: ConceptGraphManager,
        llm_client: AgentLLMClient | None = None,
    ) -> None:
        self._vector_store = vector_store
        self._graph_manager = graph_manager
        self._llm_client = llm_client
        self._question_bank: dict[str, StoredQuizItem] = {}
        self._workflow = self._compile_workflow()

    def _compile_workflow(self):
        builder = StateGraph(VyomAgentState)

        builder.add_node("quiz_generator", self._quiz_generator_node)
        builder.add_node("diagnostic", self._diagnostic_node)
        builder.add_node("remediation_tutor", self._remediation_tutor_node)

        builder.add_conditional_edges(
            START,
            self._route_entry,
            {
                "quiz_generator": "quiz_generator",
                "diagnostic": "diagnostic",
            },
        )
        builder.add_edge("quiz_generator", END)
        builder.add_conditional_edges(
            "diagnostic",
            self._route_after_diagnostic,
            {
                "remediation_tutor": "remediation_tutor",
                "end": END,
            },
        )
        builder.add_edge("remediation_tutor", END)

        return builder.compile()

    @staticmethod
    def _route_entry(state: VyomAgentState) -> str:
        if state.get("task") == "evaluate_and_remediate":
            return "diagnostic"
        return "quiz_generator"

    @staticmethod
    def _route_after_diagnostic(state: VyomAgentState) -> str:
        if state.get("needs_remediation"):
            return "remediation_tutor"
        return "end"

    # ------------------------------------------------------------------
    # Public Entrypoints
    # ------------------------------------------------------------------

    def generate_next_quiz(
        self,
        workspace_id: str,
        concept_id: str | None = None,
        question_type: QuestionType = QuestionType.MCQ,
        difficulty: Difficulty | None = None,
    ) -> tuple[QuizQuestion, str]:
        """Run the Quiz Generator Agent via LangGraph and return (QuizQuestion, reason)."""
        if concept_id:
            node = self._graph_manager.get_node(workspace_id, concept_id)
            reason = f"Selected requested concept '{node.label}'"
        else:
            node, reason = self._graph_manager.select_next_concept(workspace_id)

        resolved_difficulty = difficulty or _adaptive_difficulty(node.mastery_score)
        prereq_labels = [
            self._graph_manager.get_node(workspace_id, pid).label
            for pid in node.prerequisite_ids
        ]

        chunks = self._vector_store.query_reference_chunks(
            workspace_id=workspace_id,
            query_text=f"{node.label} {node.description}",
            top_k=3,
        )

        initial_state: VyomAgentState = {
            "task": "generate_quiz",
            "workspace_id": workspace_id,
            "concept_id": node.concept_id,
            "concept_label": node.label,
            "concept_description": node.description,
            "prerequisite_ids": node.prerequisite_ids,
            "prerequisite_labels": prereq_labels,
            "question_type": question_type.value,
            "difficulty": resolved_difficulty.value,
            "retrieved_chunks": [c.model_dump() for c in chunks],
        }

        final_state = self._workflow.invoke(initial_state)
        question = QuizQuestion.model_validate(final_state["question"])
        self._question_bank[question.question_id] = StoredQuizItem(
            question=question,
            correct_option_id=str(final_state.get("correct_option_id") or ""),
            correct_answer_text=str(final_state.get("correct_answer_text") or ""),
            rubric_keywords=list(final_state.get("rubric_keywords") or []),
        )
        return question, reason

    def get_correct_answer(self, question_id: str) -> str:
        """Helper returning stored answer text or option id for testing/diagnostics."""
        item = self._question_bank.get(question_id)
        if not item:
            return ""
        return item.correct_option_id or item.correct_answer_text

    def evaluate_submission(
        self,
        workspace_id: str,
        question_id: str,
        concept_id: str,
        student_answer: str,
        question_prompt: str = "",
        question_type: QuestionType = QuestionType.MCQ,
        difficulty: Difficulty | None = None,
        correct_answer: str = "",
        rubric_keywords: list[str] | None = None,
        options: list[QuizOption] | list[dict[str, Any]] | None = None,
    ) -> QuizSubmitResponse:
        """Run Diagnostic Agent (+ Remediation Tutor Agent if needed) via LangGraph."""
        stored = self._question_bank.get(question_id)
        node = self._graph_manager.get_node(workspace_id, concept_id)

        resolved_prompt = question_prompt or (stored.question.prompt if stored else "")
        resolved_type = (
            stored.question.mode.value if stored else question_type.value
        )
        resolved_difficulty = (
            difficulty.value
            if difficulty is not None
            else (
                stored.question.difficulty.value
                if stored
                else _adaptive_difficulty(node.mastery_score).value
            )
        )
        resolved_correct_id = stored.correct_option_id if stored else ""
        resolved_correct_text = correct_answer or (
            stored.correct_answer_text if stored else ""
        )
        resolved_keywords = (
            rubric_keywords
            if rubric_keywords
            else (
                stored.rubric_keywords
                if stored
                else _extract_keywords(node.description, node.label)
            )
        )
        serialized_options = [
            opt.model_dump() if hasattr(opt, "model_dump") else dict(opt)
            for opt in (options or [])
        ]
        question_payload = (
            stored.question.model_dump()
            if stored
            else ({"options": serialized_options} if serialized_options else {})
        )

        initial_state: VyomAgentState = {
            "task": "evaluate_and_remediate",
            "workspace_id": workspace_id,
            "question_id": question_id,
            "concept_id": node.concept_id,
            "concept_label": node.label,
            "concept_description": node.description,
            "prerequisite_ids": node.prerequisite_ids,
            "question_prompt": resolved_prompt,
            "question_type": resolved_type,
            "difficulty": resolved_difficulty,
            "student_answer": student_answer,
            "correct_option_id": resolved_correct_id,
            "correct_answer": resolved_correct_text,
            "rubric_keywords": resolved_keywords,
            "question": question_payload,
        }

        final_state = self._workflow.invoke(initial_state)
        diagnostic = DiagnosticResult.model_validate(final_state["diagnostic"])
        remediation = (
            RemediationExplanation.model_validate(final_state["remediation"])
            if final_state.get("remediation")
            else None
        )
        updated_node = self._graph_manager.get_node(workspace_id, concept_id)

        trace_events = [
            AgentReasoningEvent.model_validate(ev)
            for ev in (final_state.get("reasoning_trace") or [])
        ]
        next_diff = Difficulty(
            final_state.get("next_difficulty") or resolved_difficulty
        )
        # Ensure final event in reasoning trace is difficulty_adjusted
        if not trace_events or trace_events[-1].event_type != "difficulty_adjusted":
            step_num = len(trace_events) + 1
            trace_events.append(
                AgentReasoningEvent(
                    id=f"tr-{uuid.uuid4().hex[:8]}-{step_num}",
                    step_number=step_num,
                    event_type="difficulty_adjusted",
                    title="Difficulty Adjusted",
                    detail=(
                        f"Mastery updated to {round(updated_node.mastery_score * 100)}%. "
                        f"Next diagnostic difficulty set to {next_diff.value}."
                    ),
                    status="completed" if diagnostic.is_correct else "info",
                    timestamp=_now_hhmmss(),
                    concept_label=next_diff.value,
                )
            )

        primary_citation: SourceCitation | None = None
        if remediation and remediation.citations:
            primary_citation = remediation.citations[0]
        elif stored and stored.question.source_reference:
            primary_citation = stored.question.source_reference
        elif updated_node.source_references:
            primary_citation = updated_node.source_references[0]

        explanation_text = (
            remediation.simple_explanation
            if remediation
            else (
                diagnostic.feedback
                + (f" {resolved_correct_text}" if resolved_correct_text else "")
            ).strip()
        )

        feynman_strengths = (
            list(final_state.get("feynman_strengths") or [])
            if resolved_type == QuestionType.FEYNMAN.value
            else None
        )
        feynman_gaps = (
            list(final_state.get("feynman_gaps") or [])
            if resolved_type == QuestionType.FEYNMAN.value
            else None
        )

        return QuizSubmitResponse(
            question_id=question_id,
            is_correct=diagnostic.is_correct,
            score=int(round(diagnostic.score * 100)),
            feedback=diagnostic.feedback,
            explanation=explanation_text,
            next_difficulty=next_diff,
            updated_mastery_score=updated_node.mastery_score,
            citation=primary_citation,
            feynman_strengths=feynman_strengths,
            feynman_gaps=feynman_gaps,
            reasoning_trace=trace_events,
            workspace_id=workspace_id,
            concept_id=concept_id,
            diagnostic=diagnostic,
            remediation=remediation,
            updated_node=updated_node,
        )

    # ------------------------------------------------------------------
    # LangGraph Agent 1: Quiz Generator Agent
    # ------------------------------------------------------------------

    def _quiz_generator_node(self, state: VyomAgentState) -> dict[str, Any]:
        concept_id = state["concept_id"]
        label = state["concept_label"]
        description = state.get("concept_description", "")
        q_type = QuestionType(state.get("question_type", QuestionType.MCQ.value))
        difficulty = Difficulty(state.get("difficulty", Difficulty.MEDIUM.value))
        prereq_labels = list(state.get("prerequisite_labels") or [])

        chunks = [
            IngestedChunk.model_validate(c)
            for c in (state.get("retrieved_chunks") or [])
        ]
        citations = _chunks_to_citations(chunks)
        primary_citation = citations[0] if citations else None
        context_text = "\n".join(c.text for c in chunks) or description
        keywords = _extract_keywords(context_text, label)
        question_id = f"q_{uuid.uuid4().hex[:10]}"

        generated: dict[str, Any] = {}
        if self._llm_client is not None:
            try:
                llm_prompt = (
                    f"Generate a {difficulty.value} {q_type.value} question for concept '{label}'.\n"
                    f"Description: {description}\n"
                    f"Prerequisites: {', '.join(prereq_labels) or 'None'}\n"
                    f"Reference context:\n{context_text[:2500]}\n\n"
                    "Return JSON with keys: prompt (str), hint (str), options (list of 4 strings for mcq, "
                    "empty list for feynman), correct_index (0-3 for mcq), correct_answer (str), rubric_keywords (list of str)."
                )
                generated = self._llm_client.generate_json(llm_prompt) or {}
            except Exception:
                generated = {}

        if generated.get("prompt"):
            prompt = str(generated["prompt"])
            hint = str(
                generated.get("hint")
                or f"Think about how {label} connects to {', '.join(prereq_labels) or 'its core definition'}."
            )
            raw_options = [str(o) for o in (generated.get("options") or [])]
            correct_answer_text = str(generated.get("correct_answer") or "")
            keywords = [str(k) for k in (generated.get("rubric_keywords") or keywords)]
            if q_type == QuestionType.MCQ and len(raw_options) >= 2:
                raw_options = raw_options[:4]
                raw_corr_idx = generated.get("correct_index")
                if raw_corr_idx is None and correct_answer_text:
                    corr_idx = next(
                        (
                            i
                            for i, opt in enumerate(raw_options)
                            if opt.strip().lower() == correct_answer_text.strip().lower()
                        ),
                        0,
                    )
                else:
                    corr_idx = int(raw_corr_idx or 0) % len(raw_options)
                letters = ["A", "B", "C", "D"]
                structured_options = [
                    QuizOption(id=letters[i], label=letters[i], text=opt)
                    for i, opt in enumerate(raw_options)
                ]
                correct_option_id = letters[corr_idx]
                correct_answer_text = raw_options[corr_idx]
            else:
                structured_options = None
                correct_option_id = ""
        else:
            (
                prompt,
                hint,
                structured_options,
                correct_option_id,
                correct_answer_text,
            ) = self._build_deterministic_question(
                question_id=question_id,
                label=label,
                description=description,
                context_text=context_text,
                prereq_labels=prereq_labels,
                q_type=q_type,
                difficulty=difficulty,
            )

        question = QuizQuestion(
            question_id=question_id,
            mode=q_type,
            concept_id=concept_id,
            concept_name=label,
            difficulty=difficulty,
            prompt=prompt,
            hint=hint,
            options=structured_options if q_type == QuestionType.MCQ else None,
            source_reference=primary_citation,
        )
        return {
            "question": question.model_dump(),
            "correct_option_id": correct_option_id,
            "correct_answer_text": correct_answer_text,
            "rubric_keywords": keywords,
        }

    @staticmethod
    def _build_deterministic_question(
        question_id: str,
        label: str,
        description: str,
        context_text: str,
        prereq_labels: list[str],
        q_type: QuestionType,
        difficulty: Difficulty,
    ) -> tuple[str, str, list[QuizOption] | None, str, str]:
        fact = (description or context_text).strip().splitlines()[0][:140]
        if not fact:
            fact = f"{label} builds structured understanding in this topic."
        prereq_str = ", ".join(prereq_labels) if prereq_labels else "foundational principles"
        hint = (
            f"Recall the relationship between '{label}' and {prereq_str}."
            if prereq_labels
            else f"Focus on the core definition and role of '{label}'."
        )

        if q_type == QuestionType.FEYNMAN:
            if difficulty == Difficulty.EASY:
                prompt = (
                    f"Explain '{label}' in simple everyday language as if teaching a friend, "
                    "and give one intuitive example."
                )
            elif difficulty == Difficulty.MEDIUM:
                prompt = (
                    f"Teach '{label}' without relying on memorized jargon, and explain "
                    f"how it builds on {prereq_str}."
                )
            else:
                prompt = (
                    f"Explain '{label}' from first principles, detailing how it depends on "
                    f"{prereq_str} and what breaks if a key assumption fails."
                )
            return prompt, hint, None, "", fact

        # MCQ generation across Easy / Medium / Hard with varied correct option index
        if difficulty == Difficulty.EASY:
            prompt = f"Which statement best describes '{label}'?"
        elif difficulty == Difficulty.MEDIUM:
            prompt = f"How does '{label}' apply in relation to {prereq_str}?"
        else:
            prompt = (
                f"When analyzing an edge case involving '{label}' and {prereq_str}, "
                "which principle must hold true?"
            )

        correct_text = f"{label}: {fact}"
        distractors = [
            f"{label} is completely independent of {prereq_str} and has no constraints.",
            f"{label} replaces all foundational definitions with arbitrary heuristics.",
            f"{label} only applies when core domain principles are violated.",
        ]
        # Deterministic rotation across A/B/C/D based on question_id
        slot = hashlib.blake2b(question_id.encode("utf-8"), digest_size=1).digest()[0] % 4
        ordered_texts = list(distractors)
        ordered_texts.insert(slot, correct_text)

        letters = ["A", "B", "C", "D"]
        options = [
            QuizOption(id=letters[i], label=letters[i], text=text)
            for i, text in enumerate(ordered_texts)
        ]
        return prompt, hint, options, letters[slot], correct_text

    # ------------------------------------------------------------------
    # LangGraph Agent 2: Diagnostic Agent
    # ------------------------------------------------------------------

    def _diagnostic_node(self, state: VyomAgentState) -> dict[str, Any]:
        workspace_id = state["workspace_id"]
        concept_id = state["concept_id"]
        concept_label = state["concept_label"]
        student_answer = (state.get("student_answer") or "").strip()
        q_type = QuestionType(state.get("question_type", QuestionType.MCQ.value))
        current_difficulty = Difficulty(
            state.get("difficulty", Difficulty.MEDIUM.value)
        )
        correct_option_id = (state.get("correct_option_id") or "").strip()
        correct_answer = (state.get("correct_answer") or "").strip()
        rubric_keywords = [k.lower() for k in (state.get("rubric_keywords") or [])]
        raw_question = state.get("question") or {}

        node_before = self._graph_manager.get_node(workspace_id, concept_id)
        weak_prereqs = self._graph_manager.find_prerequisite_gaps(workspace_id, concept_id)

        (
            is_correct,
            score,
            llm_mistake,
            llm_feedback,
            feynman_strengths,
            feynman_gaps,
        ) = self._evaluate_answer(
            concept_label=concept_label,
            question_prompt=state.get("question_prompt", ""),
            q_type=q_type,
            student_answer=student_answer,
            correct_option_id=correct_option_id,
            correct_answer=correct_answer,
            raw_options=raw_question.get("options") or [],
            rubric_keywords=rubric_keywords,
        )

        if is_correct:
            mistake_type = MistakeType.NONE
            feedback = llm_feedback or (
                f"Spot on! Strong grasp of '{concept_label}'."
            )
        else:
            mistake_type = llm_mistake or self._classify_mistake(
                student_answer=student_answer,
                score=score,
                prior_mastery=node_before.mastery_score,
                weak_prereqs=weak_prereqs,
            )
            feedback = llm_feedback or self._build_diagnostic_feedback(
                concept_label=concept_label,
                mistake_type=mistake_type,
                weak_prereqs=weak_prereqs,
            )

        prev_score, updated_node = self._graph_manager.update_mastery(
            workspace_id=workspace_id,
            concept_id=concept_id,
            score_earned=score,
            is_correct=is_correct,
            mistake_type=mistake_type,
        )

        backtrack_triggered, rec_node, gap_labels = (
            self._graph_manager.trigger_backtracking(
                workspace_id=workspace_id,
                concept_id=concept_id,
                mistake_type=mistake_type,
                is_correct=is_correct,
            )
        )

        next_diff = _step_difficulty(
            current_difficulty, is_correct, updated_node.mastery_score
        )

        # Build Live Agent Reasoning Trace events matching vyom.ts event types
        trace: list[dict[str, Any]] = []
        now = _now_hhmmss()
        trace.append(
            AgentReasoningEvent(
                id=f"tr-{uuid.uuid4().hex[:8]}-1",
                step_number=1,
                event_type="answer_evaluated",
                title="Answer Evaluated",
                detail=(
                    f"Scored {int(round(score * 100))}/100 on {q_type.value.upper()} check for '{concept_label}'."
                ),
                status="success" if is_correct else "warning",
                timestamp=now,
                concept_label=concept_label,
                metadata={"score": int(round(score * 100))},
            ).model_dump()
        )

        if not is_correct:
            step = 2
            trace.append(
                AgentReasoningEvent(
                    id=f"tr-{uuid.uuid4().hex[:8]}-{step}",
                    step_number=step,
                    event_type="mistake_classified",
                    title="Mistake Classified",
                    detail=f"Classified response error as '{mistake_type.value}'.",
                    status="warning",
                    timestamp=now,
                    concept_label=mistake_type.value,
                ).model_dump()
            )
            if weak_prereqs:
                step += 1
                top_weak = weak_prereqs[0]
                trace.append(
                    AgentReasoningEvent(
                        id=f"tr-{uuid.uuid4().hex[:8]}-{step}",
                        step_number=step,
                        event_type="missing_prerequisite_detected",
                        title="Missing Prerequisite Detected",
                        detail=(
                            f"Upstream prerequisite '{top_weak.label}' is {top_weak.status} "
                            f"({round(top_weak.mastery_score * 100)}%)."
                        ),
                        status="warning",
                        timestamp=now,
                        concept_label=top_weak.label,
                    ).model_dump()
                )
            if backtrack_triggered and rec_node:
                step += 1
                trace.append(
                    AgentReasoningEvent(
                        id=f"tr-{uuid.uuid4().hex[:8]}-{step}",
                        step_number=step,
                        event_type="backtracking_initiated",
                        title="Backtracking Initiated",
                        detail=(
                            f"Graph DAG backtracked to reinforce prerequisite '{rec_node.label}'."
                        ),
                        status="info",
                        timestamp=now,
                        concept_label=rec_node.label,
                    ).model_dump()
                )

        diagnostic = DiagnosticResult(
            is_correct=is_correct,
            score=round(score, 4),
            mistake_type=mistake_type,
            feedback=feedback,
            prerequisite_gaps=gap_labels,
            backtrack_triggered=backtrack_triggered,
            recommended_concept_id=rec_node.concept_id if rec_node else None,
            recommended_concept_label=rec_node.label if rec_node else None,
            previous_mastery_score=round(prev_score, 4),
            updated_mastery_score=updated_node.mastery_score,
            updated_state=updated_node.state,
        )

        needs_remediation = not is_correct
        remediation_target_id = (
            rec_node.concept_id if (backtrack_triggered and rec_node) else concept_id
        )
        remediation_target_label = (
            rec_node.label if (backtrack_triggered and rec_node) else concept_label
        )

        return {
            "diagnostic": diagnostic.model_dump(),
            "reasoning_trace": trace,
            "feynman_strengths": feynman_strengths,
            "feynman_gaps": feynman_gaps,
            "next_difficulty": next_diff.value,
            "needs_remediation": needs_remediation,
            "remediation_concept_id": remediation_target_id,
            "remediation_concept_label": remediation_target_label,
        }

    @staticmethod
    def _resolve_mcq_selection(
        student_answer: str,
        raw_options: list[dict[str, Any]],
    ) -> tuple[str, str]:
        """Resolve an MCQ submission ('A', option label, or option text) to (id, text)."""
        ans_low = student_answer.lower().strip()
        for opt in raw_options:
            opt_id = str(opt.get("id", "")).strip()
            opt_label = str(opt.get("label", "")).strip()
            opt_text = str(opt.get("text", "")).strip()
            if ans_low in {opt_id.lower(), opt_label.lower(), opt_text.lower()} and ans_low:
                return opt_id or opt_label, opt_text
        return "", ""

    @staticmethod
    def _format_mcq_options(raw_options: list[dict[str, Any]]) -> str:
        """Render MCQ options for LLM diagnostic prompts."""
        lines: list[str] = []
        for opt in raw_options:
            opt_id = str(opt.get("id") or opt.get("label") or "").strip()
            opt_text = str(opt.get("text", "")).strip()
            if opt_id and opt_text:
                lines.append(f"{opt_id}: {opt_text}")
            elif opt_text:
                lines.append(opt_text)
        return "\n".join(lines)

    def _evaluate_answer(
        self,
        concept_label: str,
        question_prompt: str,
        q_type: QuestionType,
        student_answer: str,
        correct_option_id: str,
        correct_answer: str,
        raw_options: list[dict[str, Any]],
        rubric_keywords: list[str],
    ) -> tuple[
        bool,
        float,
        MistakeType | None,
        str,
        list[str],
        list[str],
    ]:
        if not student_answer:
            return False, 0.0, None, "", [], ["No explanation provided."]

        ans_low = student_answer.lower().strip()
        corr_low = correct_answer.lower().strip()
        corr_id_low = correct_option_id.lower().strip()

        if q_type == QuestionType.MCQ:
            selected_id, selected_text = self._resolve_mcq_selection(
                student_answer, raw_options
            )
            selected_low = selected_text.lower().strip()
            selected_id_low = selected_id.lower().strip()
            selected_display = (
                f"{selected_id}: {selected_text}"
                if selected_id and selected_text
                else (selected_text or student_answer)
            )
            options_block = self._format_mcq_options(raw_options)

            if corr_id_low or corr_low:
                is_correct = bool(
                    (corr_id_low and ans_low == corr_id_low)
                    or (corr_id_low and selected_id_low and selected_id_low == corr_id_low)
                    or (
                        corr_low
                        and (
                            ans_low == corr_low
                            or (selected_low and selected_low == corr_low)
                            or (ans_low in corr_low and len(ans_low) > 8)
                        )
                    )
                )
                if is_correct:
                    ok_feedback = (
                        f"Spot on! Option {correct_option_id} ({correct_answer}) is correct."
                        if correct_option_id and correct_answer
                        else ""
                    )
                    return True, 1.0, MistakeType.NONE, ok_feedback, [], []

                compare_text = selected_low or ans_low
                ans_tokens = set(re.findall(r"[a-z0-9]{3,}", compare_text))
                corr_tokens = set(re.findall(r"[a-z0-9]{3,}", corr_low))
                overlap = (
                    len(ans_tokens & corr_tokens) / max(1, len(corr_tokens))
                    if corr_tokens
                    else 0.0
                )
                fallback_score = round(overlap * 0.45, 2)

                if self._llm_client is not None:
                    try:
                        expected_display = (
                            f"{correct_option_id}: {correct_answer}"
                            if correct_option_id and correct_answer
                            else (correct_answer or correct_option_id)
                        )
                        eval_prompt = (
                            f"Evaluate this incorrect MCQ selection for '{concept_label}'.\n"
                            f"Question: {question_prompt}\n"
                            + (f"Options:\n{options_block}\n" if options_block else "")
                            + f"Correct option: {expected_display}\n"
                            f"Student selected option: {selected_display}\n"
                            "Note: The student selected a multiple-choice option above; explain why "
                            "the chosen option is incorrect compared to the correct option (do NOT say "
                            "the answer is insufficient merely for being an option letter).\n"
                            "Return JSON: {mistake_type ('Missing Prerequisite'|'Conceptual Misconception'|'Careless Slip'), "
                            "feedback (str)}."
                        )
                        res = self._llm_client.generate_json(eval_prompt) or {}
                        raw_mt = str(res.get("mistake_type") or "")
                        mt = (
                            MistakeType(raw_mt)
                            if raw_mt in {m.value for m in MistakeType} and raw_mt != MistakeType.NONE.value
                            else None
                        )
                        return False, fallback_score, mt, str(res.get("feedback") or ""), [], []
                    except Exception:
                        pass

                return False, fallback_score, None, "", [], []

            # No stored answer key (e.g., server restarted mid-quiz): ask LLM with full option text
            if self._llm_client is not None:
                try:
                    eval_prompt = (
                        f"Evaluate this MCQ student selection for '{concept_label}'.\n"
                        f"Question: {question_prompt}\n"
                        + (f"Options:\n{options_block}\n" if options_block else "")
                        + f"Student selected option: {selected_display}\n"
                        "Judge correctness based on the full text of the selected option above "
                        "(do NOT penalize the student for submitting an option letter).\n"
                        "Return JSON: {is_correct (bool), score (0.0-1.0), "
                        "mistake_type ('None'|'Missing Prerequisite'|'Conceptual Misconception'|'Careless Slip'), "
                        "feedback (str)}."
                    )
                    res = self._llm_client.generate_json(eval_prompt) or {}
                    if "is_correct" in res:
                        is_ok = bool(res["is_correct"])
                        sc = max(0.0, min(1.0, float(res.get("score", 1.0 if is_ok else 0.2))))
                        raw_mt = str(res.get("mistake_type") or "None")
                        mt = (
                            MistakeType(raw_mt)
                            if raw_mt in {m.value for m in MistakeType}
                            else None
                        )
                        return is_ok, sc, mt, str(res.get("feedback") or ""), [], []
                except Exception:
                    pass

            return False, 0.0, None, "", [], []

        if self._llm_client is not None:
            try:
                eval_prompt = (
                    f"Evaluate this {q_type.value} student answer for '{concept_label}'.\n"
                    f"Question: {question_prompt}\n"
                    f"Expected answer: {correct_answer or correct_option_id}\n"
                    f"Student answer: {student_answer}\n"
                    "Return JSON: {is_correct (bool), score (0.0-1.0), "
                    "mistake_type ('None'|'Missing Prerequisite'|'Conceptual Misconception'|'Careless Slip'), "
                    "feedback (str), feynman_strengths (list of str), feynman_gaps (list of str)}."
                )
                res = self._llm_client.generate_json(eval_prompt) or {}
                if "is_correct" in res:
                    is_ok = bool(res["is_correct"])
                    sc = max(0.0, min(1.0, float(res.get("score", 1.0 if is_ok else 0.2))))
                    raw_mt = str(res.get("mistake_type") or "None")
                    mt = (
                        MistakeType(raw_mt)
                        if raw_mt in {m.value for m in MistakeType}
                        else None
                    )
                    return (
                        is_ok,
                        sc,
                        mt,
                        str(res.get("feedback") or ""),
                        [str(s) for s in (res.get("feynman_strengths") or [])],
                        [str(g) for g in (res.get("feynman_gaps") or [])],
                    )
            except Exception:
                pass

        # Feynman evaluation via rubric keyword & concept coverage
        ans_tokens = set(re.findall(r"[a-z0-9]{3,}", ans_low))
        if not rubric_keywords and corr_low:
            rubric_keywords = re.findall(r"[a-z0-9]{4,}", corr_low)[:5]

        matched_kws = [
            kw for kw in rubric_keywords if kw in ans_low or kw in ans_tokens
        ]
        missed_kws = [kw for kw in rubric_keywords if kw not in matched_kws]
        coverage = len(matched_kws) / max(1, len(rubric_keywords))
        word_count = len(student_answer.split())
        length_ok = word_count >= 5
        score = min(1.0, coverage * 0.85 + (0.15 if length_ok else 0.0))
        is_correct = score >= 0.55 and length_ok

        strengths: list[str] = []
        if matched_kws:
            strengths.append(
                f"Correctly referenced core terms: {', '.join(matched_kws[:3])}"
            )
        if word_count >= 12:
            strengths.append("Provided a clear, connected explanation in your own words")

        gaps: list[str] = []
        if missed_kws:
            gaps.append(
                f"Explicitly connect key ideas: {', '.join(missed_kws[:3])}"
            )
        if not length_ok:
            gaps.append("Expand your explanation with at least one complete sentence or example")

        return is_correct, round(score, 2), None, "", strengths, gaps

    @staticmethod
    def _classify_mistake(
        student_answer: str,
        score: float,
        prior_mastery: float,
        weak_prereqs: list[ConceptNode],
    ) -> MistakeType:
        ans_low = student_answer.lower()
        if weak_prereqs and (
            not student_answer
            or "don't know" in ans_low
            or "not sure" in ans_low
            or score < 0.25
            or any(p.state == MasteryState.GAP for p in weak_prereqs)
        ):
            if score < 0.45:
                return MistakeType.MISSING_PREREQUISITE

        if score >= 0.35 or prior_mastery >= 0.65:
            return MistakeType.CARELESS_SLIP

        return MistakeType.CONCEPTUAL_MISCONCEPTION

    @staticmethod
    def _build_diagnostic_feedback(
        concept_label: str,
        mistake_type: MistakeType,
        weak_prereqs: list[ConceptNode],
    ) -> str:
        if mistake_type == MistakeType.MISSING_PREREQUISITE and weak_prereqs:
            return (
                f"Missing Prerequisite while solving '{concept_label}' — "
                f"review '{weak_prereqs[0].label}' first."
            )
        if mistake_type == MistakeType.CARELESS_SLIP:
            return (
                f"Careless Slip on '{concept_label}' — close, double-check the exact condition."
            )
        return f"Conceptual Misconception on '{concept_label}' — revisit the core rule."

    # ------------------------------------------------------------------
    # LangGraph Agent 3: Remediation Tutor Agent
    # ------------------------------------------------------------------

    def _remediation_tutor_node(self, state: VyomAgentState) -> dict[str, Any]:
        workspace_id = state["workspace_id"]
        target_id = state.get("remediation_concept_id") or state["concept_id"]
        target_node = self._graph_manager.get_node(workspace_id, target_id)

        chunks = self._vector_store.query_reference_chunks(
            workspace_id=workspace_id,
            query_text=f"{target_node.label} {target_node.description}",
            top_k=3,
        )
        citations = _chunks_to_citations(chunks)
        context_text = "\n\n".join(c.text for c in chunks)

        generated: dict[str, Any] = {}
        if self._llm_client is not None:
            try:
                tutor_prompt = (
                    f"Act as a patient Remediation Tutor. Explain '{target_node.label}' in simple, "
                    "intuitive language using ONLY the provided reference chunks.\n"
                    f"Reference chunks:\n{context_text[:3000]}\n\n"
                    "Return JSON: {simple_explanation (str), key_takeaways (list of 3 short strings)}."
                )
                generated = self._llm_client.generate_json(tutor_prompt) or {}
            except Exception:
                generated = {}

        if generated.get("simple_explanation"):
            simple_explanation = str(generated["simple_explanation"])
            takeaways = [str(t) for t in (generated.get("key_takeaways") or [])][:4]
        else:
            simple_explanation, takeaways = self._build_grounded_remediation(
                target_node=target_node,
                chunks=chunks,
            )

        remediation = RemediationExplanation(
            target_concept_id=target_node.concept_id,
            target_concept_label=target_node.label,
            simple_explanation=simple_explanation,
            key_takeaways=takeaways,
            citations=citations,
        )

        trace = list(state.get("reasoning_trace") or [])
        step_num = len(trace) + 1
        cite_label = (
            f"{citations[0].filename} (p. {citations[0].page})"
            if citations
            else target_node.label
        )
        trace.append(
            AgentReasoningEvent(
                id=f"tr-{uuid.uuid4().hex[:8]}-{step_num}",
                step_number=step_num,
                event_type="remediation_suggested",
                title="Remediation Suggested",
                detail=(
                    f"Generated source-grounded explanation for '{target_node.label}' "
                    f"referencing {cite_label}."
                ),
                status="completed",
                timestamp=_now_hhmmss(),
                concept_label=f"p. {citations[0].page}" if citations else target_node.label,
            ).model_dump()
        )

        return {"remediation": remediation.model_dump(), "reasoning_trace": trace}

    @staticmethod
    def _build_grounded_remediation(
        target_node: ConceptNode,
        chunks: list[IngestedChunk],
    ) -> tuple[str, list[str]]:
        if chunks:
            lead = re.sub(r"\s+", " ", chunks[0].text.strip())[:280]
            citation_ref = f"{chunks[0].filename} (p. {chunks[0].page})"
            explanation = (
                f"In simple terms, '{target_node.label}' means: {lead} "
                f"[Source: {citation_ref}]."
            )
            takeaways = [
                f"Core idea: {target_node.description or lead[:120]}",
                f"Check source material in {citation_ref} for worked details.",
            ]
            if target_node.prerequisite_ids:
                takeaways.append(
                    f"Connects directly to prerequisite(s): {', '.join(target_node.prerequisite_ids[:2])}."
                )
            return explanation, takeaways

        explanation = (
            f"In simple terms, '{target_node.label}' focuses on: "
            f"{target_node.description or 'the foundational rule for this topic'}. "
            "Upload reference textbook or slide pages to receive page-cited examples."
        )
        takeaways = [
            target_node.description or f"Understand the core definition of {target_node.label}.",
            "Practice explaining the concept step-by-step in plain words.",
        ]
        return explanation, takeaways
