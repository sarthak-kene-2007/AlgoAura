"""Tests for Member 1's LangGraph Multi-Agent System."""

import uuid

from ai_engine.agents import VyomAgentOrchestrator
from ai_engine.concept_graph import ConceptGraphManager
from ai_engine.schemas import Difficulty, IngestedChunk, MistakeType, QuestionType, SourceType
from ai_engine.vector_store import ChromaVectorStore


def _setup_orchestrator() -> tuple[VyomAgentOrchestrator, ConceptGraphManager, str]:
    ws_id = "ws-agents"
    store = ChromaVectorStore(collection_name=f"test_agents_{uuid.uuid4().hex[:8]}")
    chunks = [
        IngestedChunk(
            chunk_id="a1",
            workspace_id=ws_id,
            text=(
                "# Limits\nA limit describes the value a function approaches as input nears a point.\n"
                "# Derivatives\nA derivative is the instantaneous rate of change computed from limits.\n"
                "# Chain Rule\nThe chain rule differentiates composite functions f(g(x)) as f'(g(x))*g'(x).\n"
            ),
            source_type=SourceType.TEXTBOOK,
            filename="calc.pdf",
            page=4,
        )
    ]
    store.index_chunks(ws_id, chunks)
    mgr = ConceptGraphManager()
    mgr.update_from_chunks(ws_id, chunks)
    orch = VyomAgentOrchestrator(vector_store=store, graph_manager=mgr)
    return orch, mgr, ws_id


def test_quiz_generator_supports_mcq_feynman_and_all_difficulties() -> None:
    orch, mgr, ws_id = _setup_orchestrator()
    nodes = mgr.get_graph_response(ws_id).nodes
    target_id = nodes[0].concept_id

    for difficulty in (Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD):
        mcq, _ = orch.generate_next_quiz(
            workspace_id=ws_id,
            concept_id=target_id,
            question_type=QuestionType.MCQ,
            difficulty=difficulty,
        )
        assert mcq.question_type == QuestionType.MCQ
        assert mcq.difficulty == difficulty
        assert len(mcq.options) == 4
        assert mcq.correct_answer in mcq.options
        assert len(mcq.citations) >= 1

        feynman, _ = orch.generate_next_quiz(
            workspace_id=ws_id,
            concept_id=target_id,
            question_type=QuestionType.FEYNMAN,
            difficulty=difficulty,
        )
        assert feynman.question_type == QuestionType.FEYNMAN
        assert feynman.difficulty == difficulty
        assert feynman.options == []


def test_diagnostic_and_remediation_agents_with_backtracking() -> None:
    orch, mgr, ws_id = _setup_orchestrator()
    nodes = mgr.get_graph_response(ws_id).nodes
    # Pick a downstream concept that has upstream GAP prerequisites
    downstream = next(n for n in nodes if len(n.prerequisite_ids) > 0)

    question, _ = orch.generate_next_quiz(
        workspace_id=ws_id,
        concept_id=downstream.concept_id,
        question_type=QuestionType.MCQ,
        difficulty=Difficulty.MEDIUM,
    )

    # Incorrect answer on downstream concept with weak upstream prerequisites -> Missing Prerequisite + Backtrack + Remediation
    diag, remediation, updated_node = orch.evaluate_submission(
        workspace_id=ws_id,
        question_id=question.question_id,
        concept_id=downstream.concept_id,
        student_answer="I don't know",
    )
    assert diag.is_correct is False
    assert diag.mistake_type == MistakeType.MISSING_PREREQUISITE
    assert diag.backtrack_triggered is True
    assert diag.recommended_concept_id is not None
    assert len(diag.prerequisite_gaps) >= 1
    assert remediation is not None
    assert remediation.target_concept_id == diag.recommended_concept_id
    assert len(remediation.citations) >= 1
    assert updated_node.attempts_count == 1

    # Correct answer on root concept increases mastery score
    root = nodes[0]
    root_q, _ = orch.generate_next_quiz(
        workspace_id=ws_id,
        concept_id=root.concept_id,
        question_type=QuestionType.MCQ,
        difficulty=Difficulty.EASY,
    )
    diag_ok, rem_ok, updated_root = orch.evaluate_submission(
        workspace_id=ws_id,
        question_id=root_q.question_id,
        concept_id=root.concept_id,
        student_answer=root_q.correct_answer,
    )
    assert diag_ok.is_correct is True
    assert diag_ok.mistake_type == MistakeType.NONE
    assert rem_ok is None
    assert updated_root.mastery_score > 0.0
