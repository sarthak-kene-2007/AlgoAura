"""Tests for Member 1's ChromaDB vector store and Member 2 protocol compatibility."""

import uuid

from ai_engine.schemas import IngestedChunk, SourceType
from ai_engine.vector_store import ChromaVectorStore


def _make_store() -> ChromaVectorStore:
    return ChromaVectorStore(collection_name=f"test_chunks_{uuid.uuid4().hex[:8]}")


def test_implements_member2_protocols() -> None:
    store = _make_store()
    assert callable(getattr(store, "index_chunks", None))
    assert callable(getattr(store, "query_reference_chunks", None))
    try:
        from ocr_auditor.interfaces import ChunkIndexWriter, ReferenceChunkRetriever

        assert isinstance(store, ChunkIndexWriter)
        assert isinstance(store, ReferenceChunkRetriever)
    except ImportError:
        pass


def test_index_and_query_with_workspace_and_source_filters() -> None:
    store = _make_store()
    chunks = [
        IngestedChunk(
            chunk_id="c1",
            workspace_id="ws-1",
            text="Derivatives measure the instantaneous rate of change of a function.",
            source_type=SourceType.TEXTBOOK,
            filename="calculus.pdf",
            page=12,
            chunk_index=0,
        ),
        IngestedChunk(
            chunk_id="c2",
            workspace_id="ws-1",
            text="My handwritten reminder: review limits before class.",
            source_type=SourceType.HANDWRITTEN_NOTES,
            filename="notes.png",
            page=1,
            chunk_index=0,
        ),
        IngestedChunk(
            chunk_id="c3",
            workspace_id="ws-2",
            text="Derivatives in another workspace should not leak.",
            source_type=SourceType.TEXTBOOK,
            filename="other.pdf",
            page=3,
            chunk_index=0,
        ),
    ]

    count = store.index_chunks("ws-1", chunks[:2])
    assert count == 2
    store.index_chunks("ws-2", [chunks[2]])

    results = store.query_reference_chunks(
        workspace_id="ws-1",
        query_text="instantaneous rate of change derivatives",
        source_types=[SourceType.TEXTBOOK, SourceType.SLIDES],
        top_k=5,
    )
    assert len(results) == 1
    assert results[0].chunk_id == "c1"
    assert results[0].filename == "calculus.pdf"
    assert results[0].page == 12
    assert results[0].workspace_id == "ws-1"


def test_empty_query_returns_empty_list() -> None:
    store = _make_store()
    assert store.query_reference_chunks("ws-empty", "   ", top_k=3) == []
    assert store.query_reference_chunks("ws-empty", "limits", top_k=3) == []
