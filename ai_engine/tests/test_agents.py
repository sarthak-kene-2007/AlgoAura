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
    target_id = nodes[0].id

    for difficulty in (Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD):
        mcq, _ = orch.generate_next_quiz(
            workspace_id=ws_id,
            concept_id=target_id,
            question_type=QuestionType.MCQ,
            difficulty=difficulty,
        )
        assert mcq.mode == QuestionType.MCQ
        assert mcq.concept_name == nodes[0].label
        assert mcq.difficulty == difficulty
        assert mcq.hint
        assert mcq.options is not None and len(mcq.options) == 4
        assert [opt.id for opt in mcq.options] == ["A", "B", "C", "D"]
        assert orch.get_correct_answer(mcq.question_id) in {"A", "B", "C", "D"}
        assert mcq.source_reference is not None

        feynman, _ = orch.generate_next_quiz(
            workspace_id=ws_id,
            concept_id=target_id,
            question_type=QuestionType.FEYNMAN,
            difficulty=difficulty,
        )
        assert feynman.mode == QuestionType.FEYNMAN
        assert feynman.difficulty == difficulty
        assert feynman.options is None


def test_diagnostic_and_remediation_agents_with_backtracking_and_trace() -> None:
    orch, mgr, ws_id = _setup_orchestrator()
    nodes = mgr.get_graph_response(ws_id).nodes
    downstream = next(n for n in nodes if len(n.prerequisite_ids) > 0)

    question, _ = orch.generate_next_quiz(
        workspace_id=ws_id,
        concept_id=downstream.id,
        question_type=QuestionType.MCQ,
        difficulty=Difficulty.MEDIUM,
    )

    resp = orch.evaluate_submission(
        workspace_id=ws_id,
        question_id=question.question_id,
        concept_id=downstream.id,
        student_answer="I don't know",
    )
    assert resp.is_correct is False
    assert 0 <= resp.score <= 100
    assert resp.diagnostic.mistake_type == MistakeType.MISSING_PREREQUISITE
    assert resp.diagnostic.backtrack_triggered is True
    assert resp.diagnostic.recommended_concept_id is not None
    assert len(resp.diagnostic.prerequisite_gaps) >= 1
    assert resp.remediation is not None
    assert resp.remediation.target_concept_id == resp.diagnostic.recommended_concept_id
    assert resp.citation is not None
    assert resp.updated_node.attempts_count == 1

    event_types = [ev.event_type for ev in resp.reasoning_trace]
    assert "answer_evaluated" in event_types
    assert "mistake_classified" in event_types
    assert "missing_prerequisite_detected" in event_types
    assert "backtracking_initiated" in event_types
    assert "remediation_suggested" in event_types
    assert "difficulty_adjusted" in event_types

    # Correct MCQ submission by option ID ("A".."D") increases mastery
    root = nodes[0]
    root_q, _ = orch.generate_next_quiz(
        workspace_id=ws_id,
        concept_id=root.id,
        question_type=QuestionType.MCQ,
        difficulty=Difficulty.EASY,
    )
    correct_opt_id = orch.get_correct_answer(root_q.question_id)
    ok_resp = orch.evaluate_submission(
        workspace_id=ws_id,
        question_id=root_q.question_id,
        concept_id=root.id,
        student_answer=correct_opt_id,
    )
    assert ok_resp.is_correct is True
    assert ok_resp.score == 100
    assert ok_resp.diagnostic.mistake_type == MistakeType.NONE
    assert ok_resp.remediation is None
    assert ok_resp.updated_mastery_score is not None and ok_resp.updated_mastery_score > 0.0
    assert [ev.event_type for ev in ok_resp.reasoning_trace] == [
        "answer_evaluated",
        "difficulty_adjusted",
    ]


def test_feynman_submission_returns_strengths_and_gaps() -> None:
    orch, mgr, ws_id = _setup_orchestrator()
    root = mgr.get_graph_response(ws_id).nodes[0]
    feynman_q, _ = orch.generate_next_quiz(
        workspace_id=ws_id,
        concept_id=root.id,
        question_type=QuestionType.FEYNMAN,
        difficulty=Difficulty.MEDIUM,
    )
    resp = orch.evaluate_submission(
        workspace_id=ws_id,
        question_id=feynman_q.question_id,
        concept_id=root.id,
        question_type=QuestionType.FEYNMAN,
        student_answer="Limits describe function values near a point.",
    )
    assert resp.feynman_strengths is not None
    assert resp.feynman_gaps is not None
    assert len(resp.reasoning_trace) >= 2
