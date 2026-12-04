"""LangGraph Multi-Agent System for VYOM AI (Member 1).

Implements three coordinated agents inside a LangGraph `StateGraph`:
1. Quiz Generator Agent: MCQs & Feynman-style questions at Easy/Medium/Hard difficulty.
2. Diagnostic Agent: Evaluates answers, classifies mistakes (Missing Prerequisite,
   Conceptual Misconception, Careless Slip), updates mastery scores, and triggers
   prerequisite backtracking.
3. Remediation Tutor Agent: Retrieves grounded material from ChromaDB and explains
   weak concepts in simple language with source citations.
"""

from __future__ import annotations

import json
import os
import re
import uuid
from typing import Any, Protocol

from langgraph.graph import END, START, StateGraph

from ai_engine.concept_graph import ConceptGraphManager
from ai_engine.schemas import (
    ConceptNode,
    DiagnosticResult,
    Difficulty,
    IngestedChunk,
    MasteryState,
    MistakeType,
    QuestionType,
    QuizQuestion,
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
        self._question_bank: dict[str, QuizQuestion] = {}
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
        difficulty: Difficulty = Difficulty.MEDIUM,
    ) -> tuple[QuizQuestion, str]:
        """Run the Quiz Generator Agent via LangGraph and return (QuizQuestion, reason)."""
        if concept_id:
            node = self._graph_manager.get_node(workspace_id, concept_id)
            reason = f"Selected requested concept '{node.label}'"
        else:
            node, reason = self._graph_manager.select_next_concept(workspace_id)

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
            "difficulty": difficulty.value,
            "retrieved_chunks": [c.model_dump() for c in chunks],
        }

        final_state = self._workflow.invoke(initial_state)
        question = QuizQuestion.model_validate(final_state["question"])
        self._question_bank[question.question_id] = question
        return question, reason

    def evaluate_submission(
        self,
        workspace_id: str,
        question_id: str,
        concept_id: str,
        student_answer: str,
        question_prompt: str = "",
        question_type: QuestionType = QuestionType.MCQ,
        difficulty: Difficulty = Difficulty.MEDIUM,
        correct_answer: str = "",
        rubric_keywords: list[str] | None = None,
    ) -> tuple[DiagnosticResult, RemediationExplanation | None, ConceptNode]:
        """Run Diagnostic Agent (+ Remediation Tutor Agent if needed) via LangGraph."""
        stored = self._question_bank.get(question_id)
        node = self._graph_manager.get_node(workspace_id, concept_id)

        resolved_prompt = question_prompt or (stored.prompt if stored else "")
        resolved_type = (
            stored.question_type.value if stored and not question_prompt else question_type.value
        )
        resolved_difficulty = (
            stored.difficulty.value if stored and not question_prompt else difficulty.value
        )
        resolved_correct = correct_answer or (stored.correct_answer if stored else "")
        resolved_keywords = (
            rubric_keywords
            if rubric_keywords
            else (stored.rubric_keywords if stored else _extract_keywords(node.description, node.label))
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
            "correct_answer": resolved_correct,
            "rubric_keywords": resolved_keywords,
        }

        final_state = self._workflow.invoke(initial_state)
        diagnostic = DiagnosticResult.model_validate(final_state["diagnostic"])
        remediation = (
            RemediationExplanation.model_validate(final_state["remediation"])
            if final_state.get("remediation")
            else None
        )
        updated_node = self._graph_manager.get_node(workspace_id, concept_id)
        return diagnostic, remediation, updated_node

    # ------------------------------------------------------------------
    # LangGraph Agent 1: Quiz Generator Agent
    # ------------------------------------------------------------------

    def _quiz_generator_node(self, state: VyomAgentState) -> dict[str, Any]:
        workspace_id = state["workspace_id"]
        concept_id = state["concept_id"]
        label = state["concept_label"]
        description = state.get("concept_description", "")
        q_type = QuestionType(state.get("question_type", QuestionType.MCQ.value))
        difficulty = Difficulty(state.get("difficulty", Difficulty.MEDIUM.value))
        prereq_ids = list(state.get("prerequisite_ids") or [])
        prereq_labels = list(state.get("prerequisite_labels") or [])

        chunks = [
            IngestedChunk.model_validate(c)
            for c in (state.get("retrieved_chunks") or [])
        ]
        citations = _chunks_to_citations(chunks)
        context_text = "\n".join(c.text for c in chunks) or description
        keywords = _extract_keywords(context_text, label)

        generated: dict[str, Any] = {}
        if self._llm_client is not None:
            try:
                llm_prompt = (
                    f"Generate a {difficulty.value} {q_type.value} question for concept '{label}'.\n"
                    f"Description: {description}\n"
                    f"Prerequisites: {', '.join(prereq_labels) or 'None'}\n"
                    f"Reference context:\n{context_text[:2500]}\n\n"
                    "Return JSON with keys: prompt (str), options (list of 4 strings for mcq, "
                    "empty list for feynman), correct_answer (str), rubric_keywords (list of str)."
                )
                generated = self._llm_client.generate_json(llm_prompt) or {}
            except Exception:
                generated = {}

        if generated.get("prompt"):
            prompt = str(generated["prompt"])
            options = [str(o) for o in (generated.get("options") or [])]
            correct_answer = str(generated.get("correct_answer") or "")
            keywords = [str(k) for k in (generated.get("rubric_keywords") or keywords)]
        else:
            prompt, options, correct_answer = self._build_deterministic_question(
                label=label,
                description=description,
                context_text=context_text,
                prereq_labels=prereq_labels,
                q_type=q_type,
                difficulty=difficulty,
            )

        question = QuizQuestion(
            question_id=f"q_{uuid.uuid4().hex[:10]}",
            workspace_id=workspace_id,
            concept_id=concept_id,
            concept_label=label,
            question_type=q_type,
            difficulty=difficulty,
            prompt=prompt,
            options=options if q_type == QuestionType.MCQ else [],
            correct_answer=correct_answer,
            rubric_keywords=keywords,
            prerequisite_ids=prereq_ids,
            citations=citations,
        )
        return {"question": question.model_dump()}

    @staticmethod
    def _build_deterministic_question(
        label: str,
        description: str,
        context_text: str,
        prereq_labels: list[str],
        q_type: QuestionType,
        difficulty: Difficulty,
    ) -> tuple[str, list[str], str]:
        fact = (description or context_text).strip().splitlines()[0][:140]
        if not fact:
            fact = f"{label} builds structured understanding in this topic."
        prereq_str = ", ".join(prereq_labels) if prereq_labels else "foundational principles"

        if q_type == QuestionType.FEYNMAN:
            if difficulty == Difficulty.EASY:
                prompt = (
                    f"[Feynman - Easy] Explain '{label}' in simple everyday language "
                    "and give one intuitive example."
                )
            elif difficulty == Difficulty.MEDIUM:
                prompt = (
                    f"[Feynman - Medium] Teach '{label}' to a classmate without using jargon, "
                    f"and explain how it builds on {prereq_str}."
                )
            else:
                prompt = (
                    f"[Feynman - Hard] Explain '{label}' from first principles, including "
                    f"how it depends on {prereq_str} and what breaks if a key assumption fails."
                )
            return prompt, [], fact

        # MCQ generation across Easy / Medium / Hard
        if difficulty == Difficulty.EASY:
            prompt = f"[Easy] Which statement best describes '{label}'?"
        elif difficulty == Difficulty.MEDIUM:
            prompt = (
                f"[Medium] How does '{label}' apply in relation to {prereq_str}?"
            )
        else:
            prompt = (
                f"[Hard] When analyzing a complex scenario involving '{label}' and "
                f"{prereq_str}, which principle must hold true?"
            )

        correct_opt = f"{label}: {fact}"
        options = [
            correct_opt,
            f"{label} is completely independent of {prereq_str} and has no constraints.",
            f"{label} replaces all foundational definitions with random heuristics.",
            f"{label} only applies when core principles are violated.",
        ]
        return prompt, options, correct_opt

    # ------------------------------------------------------------------
    # LangGraph Agent 2: Diagnostic Agent
    # ------------------------------------------------------------------

    def _diagnostic_node(self, state: VyomAgentState) -> dict[str, Any]:
        workspace_id = state["workspace_id"]
        concept_id = state["concept_id"]
        concept_label = state["concept_label"]
        student_answer = (state.get("student_answer") or "").strip()
        q_type = QuestionType(state.get("question_type", QuestionType.MCQ.value))
        correct_answer = (state.get("correct_answer") or "").strip()
        rubric_keywords = [k.lower() for k in (state.get("rubric_keywords") or [])]

        node_before = self._graph_manager.get_node(workspace_id, concept_id)
        weak_prereqs = self._graph_manager.find_prerequisite_gaps(workspace_id, concept_id)

        is_correct, score, llm_mistake, llm_feedback = self._evaluate_answer(
            concept_label=concept_label,
            question_prompt=state.get("question_prompt", ""),
            q_type=q_type,
            student_answer=student_answer,
            correct_answer=correct_answer,
            rubric_keywords=rubric_keywords,
            prior_mastery=node_before.mastery_score,
            weak_prereqs=weak_prereqs,
        )

        if is_correct:
            mistake_type = MistakeType.NONE
            feedback = llm_feedback or (
                f"Great work! Your answer demonstrates solid understanding of '{concept_label}'."
            )
        else:
            mistake_type = llm_mistake or self._classify_mistake(
                student_answer=student_answer,
                score=score,
                prior_mastery=node_before.mastery_score,
                weak_prereqs=weak_prereqs,
                rubric_keywords=rubric_keywords,
            )
            feedback = llm_feedback or self._build_diagnostic_feedback(
                concept_label=concept_label,
                mistake_type=mistake_type,
                correct_answer=correct_answer,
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
            "needs_remediation": needs_remediation,
            "remediation_concept_id": remediation_target_id,
            "remediation_concept_label": remediation_target_label,
        }

    def _evaluate_answer(
        self,
        concept_label: str,
        question_prompt: str,
        q_type: QuestionType,
        student_answer: str,
        correct_answer: str,
        rubric_keywords: list[str],
        prior_mastery: float,
        weak_prereqs: list[ConceptNode],
    ) -> tuple[bool, float, MistakeType | None, str]:
        if not student_answer:
            return False, 0.0, None, ""

        if self._llm_client is not None:
            try:
                eval_prompt = (
                    f"Evaluate this {q_type.value} student answer for '{concept_label}'.\n"
                    f"Question: {question_prompt}\n"
                    f"Expected answer: {correct_answer}\n"
                    f"Student answer: {student_answer}\n"
                    f"Weak prerequisites: {[p.label for p in weak_prereqs]}\n"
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
                    return is_ok, sc, mt, str(res.get("feedback") or "")
            except Exception:
                pass

        ans_low = student_answer.lower().strip()
        corr_low = correct_answer.lower().strip()

        if q_type == QuestionType.MCQ:
            if corr_low and (ans_low == corr_low or ans_low in corr_low and len(ans_low) > 8):
                return True, 1.0, MistakeType.NONE, ""
            # Handle single-letter or prefix answers like "A" / "option a" if unambiguous
            if ans_low in {"a", "option a", "1"} and corr_low:
                return True, 1.0, MistakeType.NONE, ""
            # Check partial lexical overlap with expected answer
            ans_tokens = set(re.findall(r"[a-z0-9]{3,}", ans_low))
            corr_tokens = set(re.findall(r"[a-z0-9]{3,}", corr_low))
            overlap = (
                len(ans_tokens & corr_tokens) / max(1, len(corr_tokens))
                if corr_tokens
                else 0.0
            )
            return False, round(overlap * 0.5, 2), None, ""

        # Feynman evaluation via rubric keyword & concept coverage
        ans_tokens = set(re.findall(r"[a-z0-9]{3,}", ans_low))
        if not rubric_keywords and corr_low:
            rubric_keywords = re.findall(r"[a-z0-9]{4,}", corr_low)[:5]
        matched = sum(1 for kw in rubric_keywords if kw in ans_low or kw in ans_tokens)
        coverage = matched / max(1, len(rubric_keywords))
        length_ok = len(student_answer.split()) >= 5
        score = min(1.0, coverage * 0.85 + (0.15 if length_ok else 0.0))
        is_correct = score >= 0.55 and length_ok
        return is_correct, round(score, 2), None, ""

    @staticmethod
    def _classify_mistake(
        student_answer: str,
        score: float,
        prior_mastery: float,
        weak_prereqs: list[ConceptNode],
        rubric_keywords: list[str],
    ) -> MistakeType:
        ans_low = student_answer.lower()
        # Missing Prerequisite: upstream prerequisites are weak/GAP AND answer shows missing foundational grasp
        if weak_prereqs and (
            not student_answer
            or "don't know" in ans_low
            or "not sure" in ans_low
            or score < 0.25
            or any(p.state == MasteryState.GAP for p in weak_prereqs)
        ):
            if score < 0.45:
                return MistakeType.MISSING_PREREQUISITE

        # Careless Slip: student already has solid mastery or nearly got the answer right
        if score >= 0.35 or prior_mastery >= 0.65:
            return MistakeType.CARELESS_SLIP

        # Conceptual Misconception: incorrect reasoning or contradiction of core idea
        return MistakeType.CONCEPTUAL_MISCONCEPTION

    @staticmethod
    def _build_diagnostic_feedback(
        concept_label: str,
        mistake_type: MistakeType,
        correct_answer: str,
        weak_prereqs: list[ConceptNode],
    ) -> str:
        if mistake_type == MistakeType.MISSING_PREREQUISITE and weak_prereqs:
            prereq_names = ", ".join(p.label for p in weak_prereqs[:2])
            return (
                f"Detected a Missing Prerequisite while solving '{concept_label}'. "
                f"Review upstream concept(s) first: {prereq_names}."
            )
        if mistake_type == MistakeType.CARELESS_SLIP:
            return (
                f"Careless Slip on '{concept_label}': you are close to the core idea, "
                "but double-check the exact condition or wording."
            )
        base = f"Conceptual Misconception on '{concept_label}'."
        if correct_answer:
            base += f" Key idea: {correct_answer[:180]}"
        return base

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
        return {"remediation": remediation.model_dump()}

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
