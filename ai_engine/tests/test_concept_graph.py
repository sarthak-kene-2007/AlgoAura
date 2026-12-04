"""Tests for Member 1's NetworkX Concept & Prerequisite DAG manager."""

import networkx as nx

from ai_engine.concept_graph import ConceptGraphManager, score_to_mastery_state
from ai_engine.schemas import IngestedChunk, MasteryState, MistakeType, SourceType


def test_implements_member2_protocols() -> None:
    mgr = ConceptGraphManager()
    assert callable(getattr(mgr, "update_from_chunks", None))
    assert callable(getattr(mgr, "get_workspace_concepts", None))
    assert callable(getattr(mgr, "get_concept_mastery_records", None))
    try:
        from ocr_auditor.interfaces import (
            ConceptGraphUpdater,
            ConceptListProvider,
            MasteryStateProvider,
        )

        assert isinstance(mgr, ConceptGraphUpdater)
        assert isinstance(mgr, ConceptListProvider)
        assert isinstance(mgr, MasteryStateProvider)
    except ImportError:
        pass


def test_extracts_8_to_12_connected_dag_concepts() -> None:
    mgr = ConceptGraphManager()
    chunks = [
        IngestedChunk(
            chunk_id="ch1",
            workspace_id="ws-calc",
            text=(
                "# Limits and Continuity\nLimits describe function behavior near a point.\n"
                "# Definition of Derivative\nDerivative is the limit of difference quotients.\n"
                "# Power Rule\nDifferentiate polynomial powers cleanly.\n"
                "# Product Rule\nDifferentiate products of two functions.\n"
                "# Quotient Rule\nDifferentiate ratios of functions.\n"
                "# Chain Rule\nDifferentiate composite functions using inner and outer parts.\n"
                "# Implicit Differentiation\nDifferentiate equations without solving for y.\n"
                "# Related Rates\nConnect rates of change across variables.\n"
                "# Critical Points\nWhere the first derivative equals zero or is undefined.\n"
                "# Optimization\nFind global maxima and minima under constraints.\n"
            ),
            source_type=SourceType.TEXTBOOK,
            filename="calc_ch1.pdf",
            page=1,
        )
    ]
    labels = mgr.update_from_chunks("ws-calc", chunks)
    assert 8 <= len(labels) <= 12

    graph_resp = mgr.get_graph_response("ws-calc")
    assert graph_resp.is_dag is True
    assert 8 <= graph_resp.concept_count <= 12
    assert graph_resp.nodes[0].id == graph_resp.nodes[0].concept_id
    assert graph_resp.nodes[0].status in {"gap", "developing", "mastered"}
    assert len(graph_resp.nodes[0].source_references) >= 1
    assert graph_resp.edges[0].id.startswith("e-")

    nx_graph = mgr.get_or_create_graph("ws-calc")
    assert nx.is_directed_acyclic_graph(nx_graph)
    assert nx.is_weakly_connected(nx_graph)


def test_cycle_prevention_and_mastery_state_transitions() -> None:
    mgr = ConceptGraphManager()
    spec_concepts = [
        {"concept_id": f"c{i}", "label": f"Concept {i}", "description": f"Desc {i}"}
        for i in range(8)
    ]
    # Intentionally include a cycle edge c2 -> c0 after c0 -> c1 -> c2
    spec_edges = [
        {"source": "c0", "target": "c1"},
        {"source": "c1", "target": "c2"},
        {"source": "c2", "target": "c0"},
    ]
    dag = mgr._build_dag_from_spec(spec_concepts, spec_edges)
    assert nx.is_directed_acyclic_graph(dag)
    assert not dag.has_edge("c2", "c0")

    mgr._graphs["ws-mastery"] = dag

    assert score_to_mastery_state(0.1) == MasteryState.GAP
    assert score_to_mastery_state(0.55) == MasteryState.DEVELOPING
    assert score_to_mastery_state(0.85) == MasteryState.MASTERED

    # Repeated correct answers advance c0 from GAP -> DEVELOPING -> MASTERED
    _, node = mgr.update_mastery("ws-mastery", "c0", score_earned=1.0, is_correct=True)
    assert node.state in {MasteryState.DEVELOPING, MasteryState.MASTERED}
    _, node = mgr.update_mastery("ws-mastery", "c0", score_earned=1.0, is_correct=True)
    _, node = mgr.update_mastery("ws-mastery", "c0", score_earned=1.0, is_correct=True)
    assert node.state == MasteryState.MASTERED

    # Failing c2 with Missing Prerequisite triggers backtracking to weak c1 (not mastered c0)
    triggered, rec_node, gaps = mgr.trigger_backtracking(
        "ws-mastery", "c2", MistakeType.MISSING_PREREQUISITE, is_correct=False
    )
    assert triggered is True
    assert rec_node is not None
    assert rec_node.concept_id == "c1"
    assert "Concept 1" in gaps

    records = mgr.get_concept_mastery_records("ws-mastery")
    assert len(records) == 8
    assert records[0].status == "mastered"
