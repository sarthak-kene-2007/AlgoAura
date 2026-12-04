"""ChromaDB vector store integration for VYOM AI (Member 1).

Implements Member 2's `ChunkIndexWriter` and `ReferenceChunkRetriever` protocols
and serves grounded chunks to Member 1's Concept Graph Extractor and
Remediation Tutor Agent.
"""

from __future__ import annotations

import hashlib
import math
import re
from pathlib import Path
from typing import Any, Sequence

import chromadb
from chromadb.api.types import Documents, EmbeddingFunction, Embeddings

from ai_engine.schemas import IngestedChunk, SourceType, coerce_ingested_chunk


class LocalHashEmbeddingFunction(EmbeddingFunction[Documents]):
    """Deterministic, offline-safe embedding function using token + n-gram hashing.

    Avoids downloading external embedding models during local runs or tests
    while still supporting semantic overlap and cosine similarity in ChromaDB.
    """

    def __init__(self, dimensions: int = 256) -> None:
        self._dimensions = dimensions

    def __call__(self, input: Documents) -> Embeddings:
        embeddings: Embeddings = []
        for text in input:
            vec = [0.0] * self._dimensions
            tokens = re.findall(r"[a-z0-9]+", (text or "").lower())
            features = list(tokens)
            # Include word bigrams and character trigrams for partial/phrase matching
            features.extend(
                f"{tokens[i]}_{tokens[i + 1]}" for i in range(len(tokens) - 1)
            )
            for token in tokens:
                if len(token) >= 4:
                    features.extend(
                        token[i : i + 3] for i in range(len(token) - 2)
                    )
            for feat in features:
                digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
                idx = int.from_bytes(digest[:4], "little") % self._dimensions
                sign = 1.0 if (digest[4] & 1) == 0 else -1.0
                vec[idx] += sign

            norm = math.sqrt(sum(v * v for v in vec))
            if norm > 0.0:
                vec = [v / norm for v in vec]
            else:
                vec[0] = 1.0
            embeddings.append(vec)
        return embeddings


class ChromaVectorStore:
    """ChromaDB-backed semantic store implementing ChunkIndexWriter & ReferenceChunkRetriever."""

    def __init__(
        self,
        persist_directory: str | Path | None = None,
        collection_name: str = "vyom_study_chunks",
        embedding_function: EmbeddingFunction[Documents] | None = None,
    ) -> None:
        if persist_directory is not None:
            path_str = str(persist_directory)
            Path(path_str).mkdir(parents=True, exist_ok=True)
            self._client = chromadb.PersistentClient(path=path_str)
        else:
            self._client = chromadb.EphemeralClient()

        self._embedding_fn = embedding_function or LocalHashEmbeddingFunction()
        self._collection = self._client.get_or_create_collection(
            name=collection_name,
            embedding_function=self._embedding_fn,
            metadata={"hnsw:space": "cosine"},
        )

    def index_chunks(self, workspace_id: str, chunks: Sequence[IngestedChunk | dict[str, Any]]) -> int:
        """Persist chunks in ChromaDB and return the number of indexed chunks."""
        if not chunks:
            return 0

        ids: list[str] = []
        documents: list[str] = []
        metadatas: list[dict[str, Any]] = []

        for idx, raw_chunk in enumerate(chunks):
            chunk = coerce_ingested_chunk(raw_chunk)
            text = (chunk.text or "").strip()
            if not text:
                continue

            chunk_id = chunk.chunk_id or f"{workspace_id}:{chunk.filename}:{chunk.page}:{idx}"
            source_type_val = (
                chunk.source_type.value
                if isinstance(chunk.source_type, SourceType)
                else str(chunk.source_type)
            )
            ids.append(chunk_id)
            documents.append(text)
            metadatas.append(
                {
                    "workspace_id": workspace_id,
                    "source_type": source_type_val,
                    "filename": chunk.filename,
                    "page": int(chunk.page),
                    "chunk_index": int(chunk.chunk_index),
                    "concept_id": chunk.concept_id or "",
                }
            )

        if not ids:
            return 0

        self._collection.upsert(ids=ids, documents=documents, metadatas=metadatas)
        return len(ids)

    def query_reference_chunks(
        self,
        workspace_id: str,
        query_text: str,
        source_types: list[SourceType] | None = None,
        top_k: int = 5,
    ) -> list[IngestedChunk]:
        """Return the top matching chunks for a workspace, optionally filtered by source_types."""
        query = (query_text or "").strip()
        if not query or top_k <= 0:
            return []

        where_filter = self._build_where_filter(workspace_id, source_types)
        existing = self._collection.get(where=where_filter, include=[])
        available_count = len(existing.get("ids") or [])
        if available_count == 0:
            return []

        n_results = min(top_k, available_count)
        results = self._collection.query(
            query_texts=[query],
            n_results=n_results,
            where=where_filter,
            include=["documents", "metadatas"],
        )

        return self._to_ingested_chunks(workspace_id, results)

    def get_workspace_chunks(
        self, workspace_id: str, limit: int = 100
    ) -> list[IngestedChunk]:
        """Return stored chunks for a workspace without requiring a query string."""
        results = self._collection.get(
            where={"workspace_id": workspace_id},
            limit=limit,
            include=["documents", "metadatas"],
        )
        ids = results.get("ids") or []
        docs = results.get("documents") or []
        metas = results.get("metadatas") or []

        chunks: list[IngestedChunk] = []
        for chunk_id, doc, meta in zip(ids, docs, metas):
            chunks.append(self._row_to_chunk(workspace_id, chunk_id, doc, meta or {}))
        return chunks

    @staticmethod
    def _build_where_filter(
        workspace_id: str, source_types: list[SourceType] | None
    ) -> dict[str, Any]:
        if not source_types:
            return {"workspace_id": workspace_id}
        normalized = [
            st.value if isinstance(st, SourceType) else str(st)
            for st in source_types
        ]
        if len(normalized) == 1:
            return {
                "$and": [
                    {"workspace_id": workspace_id},
                    {"source_type": normalized[0]},
                ]
            }
        return {
            "$and": [
                {"workspace_id": workspace_id},
                {"source_type": {"$in": normalized}},
            ]
        }

    def _to_ingested_chunks(
        self, workspace_id: str, results: dict[str, Any]
    ) -> list[IngestedChunk]:
        ids_batch = (results.get("ids") or [[]])[0]
        docs_batch = (results.get("documents") or [[]])[0]
        metas_batch = (results.get("metadatas") or [[]])[0]

        chunks: list[IngestedChunk] = []
        for chunk_id, doc, meta in zip(ids_batch, docs_batch, metas_batch):
            chunks.append(self._row_to_chunk(workspace_id, chunk_id, doc, meta or {}))
        return chunks

    @staticmethod
    def _row_to_chunk(
        workspace_id: str,
        chunk_id: str,
        document: str,
        meta: dict[str, Any],
    ) -> IngestedChunk:
        raw_source = str(meta.get("source_type") or SourceType.TEXTBOOK.value)
        try:
            source_type = SourceType(raw_source)
        except ValueError:
            source_type = SourceType.TEXTBOOK

        concept_id = str(meta.get("concept_id") or "") or None
        return IngestedChunk(
            chunk_id=chunk_id,
            workspace_id=str(meta.get("workspace_id") or workspace_id),
            text=document or "",
            source_type=source_type,
            filename=str(meta.get("filename") or "reference_material"),
            page=max(1, int(meta.get("page") or 1)),
            chunk_index=max(0, int(meta.get("chunk_index") or 0)),
            concept_id=concept_id,
            metadata=dict(meta),
        )
