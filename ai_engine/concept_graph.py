"""NetworkX Concept & Prerequisite Graph Extractor and Mastery Tracker (Member 1).

Maintains a Directed Acyclic Graph (DAG) of 8-12 connected learning concepts
per workspace, tracks mastery scores and GAP / DEVELOPING / MASTERED states,
and supports prerequisite gap detection and backtracking.

Implements Member 2's `ConceptGraphUpdater`, `ConceptListProvider`, and
`MasteryStateProvider` protocols.
"""

from __future__ import annotations

import json
import os
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Protocol, Sequence

import networkx as nx

from ai_engine.schemas import (
    ConceptEdge,
    ConceptMasteryRecord,
    ConceptNode,
    GraphResponse,
    IngestedChunk,
    MasteryState,
    MistakeType,
    SourceCitation,
    coerce_ingested_chunk,
)

MIN_CONCEPTS = 8
MAX_CONCEPTS = 12

_STOPWORDS = frozenset(
    {
        "about", "above", "after", "again", "against", "almost", "alone", "along",
        "already", "also", "although", "always", "among", "another", "any", "around",
        "because", "been", "before", "being", "below", "between", "both", "could",
        "does", "doing", "done", "during", "each", "either", "enough", "even",
        "every", "example", "first", "found", "from", "further", "given", "have",
        "having", "here", "however", "important", "into", "itself", "just", "large",
        "later", "least", "less", "like", "made", "make", "many", "might", "more",
        "most", "much", "must", "neither", "never", "often", "only", "other",
        "otherwise", "over", "part", "same", "several", "should", "since", "small",
        "some", "such", "than", "that", "their", "them", "then", "there", "these",
        "they", "this", "those", "though", "through", "thus", "under", "until",
        "upon", "used", "using", "very", "what", "when", "where", "whereas",
        "which", "while", "with", "within", "without", "would", "chapter", "slide",
        "page", "note", "notes", "section", "figure", "table", "study", "concept",
    }
)

_DEFAULT_CONCEPT_CHAIN: list[tuple[str, str]] = [
    ("Foundational Definitions", "Core terminology and basic definitions for the subject."),
    ("Core Principles", "Fundamental laws and governing rules of the domain."),
    ("Symbolic Representation", "Notation, equations, and formal representations."),
    ("Structural Relationships", "How core components interact and depend on one another."),
    ("Analytical Methods", "Step-by-step procedures for analyzing standard problems."),
    ("Problem Formulation", "Translating real scenarios into structured domain models."),
    ("Edge Cases & Constraints", "Boundary conditions, assumptions, and failure modes."),
    ("Applied Synthesis", "Combining multiple concepts to solve multi-step problems."),
]


class GraphExtractorLLMClient(Protocol):
    """Optional LLM client protocol for extracting concept DAGs from text."""

    def extract_concept_dag(self, combined_text: str) -> dict[str, Any]:
        """Return {'concepts': [...], 'edges': [{'source': ..., 'target': ...}]}."""
        ...


class GeminiGraphExtractorLLMClient:
    """Optional Gemini client for extracting 8-12 concepts & prerequisite edges."""

    def __init__(self, api_key: str | None = None, model: str | None = None) -> None:
        self._api_key = api_key or os.getenv("GEMINI_API_KEY", "").strip()
        self._model = model or os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

    @property
    def is_configured(self) -> bool:
        return bool(self._api_key)

    def extract_concept_dag(self, combined_text: str) -> dict[str, Any]:
        if not self._api_key:
            return {}
        from google import genai  # type: ignore

        client = genai.Client(api_key=self._api_key)
        prompt = (
            "Extract 8 to 12 connected learning concepts and their directed prerequisite "
            "relationships from the following study material. Ensure the graph is a DAG "
            "(no cycles) where `source` is a prerequisite for `target`.\n"
            "Return strict JSON only:\n"
            '{"concepts": [{"concept_id": "slug", "label": "Name", "description": "Short summary"}], '
            '"edges": [{"source": "prereq_slug", "target": "dependent_slug"}]}\n\n'
            f"Material:\n{combined_text[:10000]}"
        )
        response = client.models.generate_content(model=self._model, contents=prompt)
        raw = (response.text or "").strip()
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if not match:
            return {}
        return json.loads(match.group(0))


def score_to_mastery_state(score: float) -> MasteryState:
    """Map normalized mastery score [0.0, 1.0] to GAP, DEVELOPING, or MASTERED."""
    if score < 0.45:
        return MasteryState.GAP
    if score < 0.80:
        return MasteryState.DEVELOPING
    return MasteryState.MASTERED


def _slugify(label: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "_", label.lower()).strip("_")
    return slug or "concept"


class ConceptGraphManager:
    """Manages per-workspace NetworkX DAGs, mastery states, and backtracking."""

    def __init__(
        self,
        llm_client: GraphExtractorLLMClient | None = None,
        persistence: Any | None = None,
    ) -> None:
        self._graphs: dict[str, nx.DiGraph] = {}
        self._llm_client = llm_client
        self._persistence = persistence

    def has_graph(self, workspace_id: str) -> bool:
        """Return True if workspace graph exists in memory or persisted SQLite storage."""
        if workspace_id in self._graphs:
            return True
        loaded = self._load_persisted_graph(workspace_id)
        if loaded is not None:
            self._graphs[workspace_id] = loaded
            return True
        return False

    def _load_persisted_graph(self, workspace_id: str) -> nx.DiGraph | None:
        if self._persistence is None:
            return None
        snapshot = self._persistence.load_graph(workspace_id)
        if not snapshot or not snapshot.get("nodes"):
            return None

        graph = nx.DiGraph()
        for node in snapshot["nodes"]:
            cid = node["id"]
            score = float(node.get("mastery_score", 0.0))
            raw_reviewed = node.get("last_reviewed_at")
            reviewed_dt: datetime | None = None
            if isinstance(raw_reviewed, str) and raw_reviewed:
                try:
                    reviewed_dt = datetime.fromisoformat(raw_reviewed)
                except ValueError:
                    reviewed_dt = None
            elif isinstance(raw_reviewed, datetime):
                reviewed_dt = raw_reviewed

            desc = str(node.get("description", ""))
            graph.add_node(
                cid,
                label=str(node["label"]),
                description=desc,
                learning_summary=desc,
                category=str(node.get("category") or "Core Concept"),
                source_references=list(node.get("source_references") or []),
                mastery_score=score,
                state=score_to_mastery_state(score),
                last_reviewed_at=reviewed_dt,
                attempts_count=int(node.get("attempts_count", 0)),
                correct_count=int(node.get("correct_count", 0)),
            )

        for edge in snapshot.get("edges") or []:
            u, v = edge["source"], edge["target"]
            if u in graph and v in graph and u != v and not nx.has_path(graph, v, u):
                graph.add_edge(u, v, relation="prerequisite")
        return graph

    def _persist_graph(self, workspace_id: str, graph: nx.DiGraph) -> None:
        if self._persistence is None:
            return
        nodes_payload = []
        for node_id in nx.topological_sort(graph):
            data = graph.nodes[node_id]
            state: MasteryState = data["state"]
            nodes_payload.append(
                {
                    "id": node_id,
                    "label": str(data["label"]),
                    "mastery_score": float(data["mastery_score"]),
                    "status": state.value,
                    "last_reviewed_at": data.get("last_reviewed_at"),
                    "description": str(data.get("description", "")),
                    "category": str(data.get("category", "Core Concept")),
                    "source_references": list(data.get("source_references") or []),
                    "attempts_count": int(data.get("attempts_count", 0)),
                    "correct_count": int(data.get("correct_count", 0)),
                }
            )
        edges_payload = [{"source": u, "target": v} for u, v in graph.edges()]
        self._persistence.save_graph(workspace_id, nodes_payload, edges_payload)

    def get_or_create_graph(self, workspace_id: str) -> nx.DiGraph:
        """Return an existing workspace DAG or initialize a connected 8-concept starter DAG."""
        if workspace_id not in self._graphs:
            persisted = self._load_persisted_graph(workspace_id)
            if persisted is not None:
                self._graphs[workspace_id] = persisted
            else:
                graph = self._build_dag_from_spec(
                    concepts=[
                        {
                            "concept_id": _slugify(label),
                            "label": label,
                            "description": desc,
                        }
                        for label, desc in _DEFAULT_CONCEPT_CHAIN
                    ],
                    edges=[
                        {
                            "source": _slugify(_DEFAULT_CONCEPT_CHAIN[i][0]),
                            "target": _slugify(_DEFAULT_CONCEPT_CHAIN[i + 1][0]),
                        }
                        for i in range(len(_DEFAULT_CONCEPT_CHAIN) - 1)
                    ],
                )
                self._graphs[workspace_id] = graph
                self._persist_graph(workspace_id, graph)
        return self._graphs[workspace_id]

    def update_from_chunks(
        self, workspace_id: str, chunks: Sequence[IngestedChunk | dict[str, Any]]
    ) -> list[str]:
        """Extract/update 8-12 connected DAG concepts from chunks and return labels."""
        normalized_chunks = [coerce_ingested_chunk(c) for c in chunks]
        combined_text = "\n\n".join(c.text for c in normalized_chunks if c.text.strip())
        if not combined_text.strip():
            graph = self.get_or_create_graph(workspace_id)
            return [str(graph.nodes[n]["label"]) for n in nx.topological_sort(graph)]

        # Preserve prior mastery stats if concepts match across re-extractions
        if workspace_id not in self._graphs:
            persisted = self._load_persisted_graph(workspace_id)
            if persisted is not None:
                self._graphs[workspace_id] = persisted
        previous_nodes = (
            dict(self._graphs[workspace_id].nodes(data=True))
            if workspace_id in self._graphs
            else {}
        )

        extracted: dict[str, Any] = {}
        if self._llm_client is not None:
            try:
                extracted = self._llm_client.extract_concept_dag(combined_text) or {}
            except Exception:
                extracted = {}

        if extracted.get("concepts"):
            concepts = list(extracted["concepts"])
            edges = list(extracted.get("edges") or [])
        else:
            concepts, edges = self._extract_concepts_deterministic(normalized_chunks)

        concepts, edges = self._normalize_to_8_12_connected(concepts, edges, combined_text)
        graph = self._build_dag_from_spec(
            concepts,
            edges,
            previous_nodes=previous_nodes,
            chunks=normalized_chunks,
        )
        self._graphs[workspace_id] = graph
        self._persist_graph(workspace_id, graph)
        return [str(graph.nodes[n]["label"]) for n in nx.topological_sort(graph)]

    def get_workspace_concepts(self, workspace_id: str) -> list[str]:
        """Member 2 ConceptListProvider protocol: return concept labels in topological order."""
        graph = self.get_or_create_graph(workspace_id)
        return [str(graph.nodes[n]["label"]) for n in nx.topological_sort(graph)]

    def get_concept_mastery_records(
        self, workspace_id: str
    ) -> list[ConceptMasteryRecord]:
        """Member 2 MasteryStateProvider protocol: return ConceptMasteryRecord list."""
        graph = self.get_or_create_graph(workspace_id)
        records: list[ConceptMasteryRecord] = []
        for node_id in nx.topological_sort(graph):
            data = graph.nodes[node_id]
            state: MasteryState = data["state"]
            records.append(
                ConceptMasteryRecord(
                    concept_id=node_id,
                    label=str(data["label"]),
                    mastery_score=float(data["mastery_score"]),
                    status=state.value.lower(),  # "gap" | "developing" | "mastered"
                    last_reviewed_at=data.get("last_reviewed_at"),
                    prerequisite_ids=list(graph.predecessors(node_id)),
                )
            )
        return records

    def _node_to_schema(self, graph: nx.DiGraph, node_id: str) -> ConceptNode:
        data = graph.nodes[node_id]
        state: MasteryState = data["state"]
        desc = str(data.get("description", ""))
        raw_refs = data.get("source_references") or []
        source_refs = [
            r if isinstance(r, SourceCitation) else SourceCitation.model_validate(r)
            for r in raw_refs
        ]
        return ConceptNode(
            id=node_id,
            concept_id=node_id,
            label=str(data["label"]),
            status=state.value.lower(),  # "gap" | "developing" | "mastered"
            state=state,
            mastery_score=round(float(data["mastery_score"]), 4),
            category=str(data.get("category") or "Core Concept"),
            prerequisite_ids=list(graph.predecessors(node_id)),
            dependent_ids=list(graph.successors(node_id)),
            source_references=source_refs,
            learning_summary=str(data.get("learning_summary") or desc),
            description=desc,
            last_reviewed_at=data.get("last_reviewed_at"),
            attempts_count=int(data.get("attempts_count", 0)),
            correct_count=int(data.get("correct_count", 0)),
        )

    def get_graph_response(
        self, workspace_id: str, vector_store: Any | None = None
    ) -> GraphResponse:
        """Build the GraphResponse for GET /api/workspace/{id}/graph."""
        graph = self.get_or_create_graph(workspace_id)
        nodes: list[ConceptNode] = []
        summary = {
            MasteryState.GAP.value: 0,
            MasteryState.DEVELOPING.value: 0,
            MasteryState.MASTERED.value: 0,
        }
        for node_id in nx.topological_sort(graph):
            data = graph.nodes[node_id]
            if vector_store is not None and not data.get("source_references"):
                matched = vector_store.query_reference_chunks(
                    workspace_id=workspace_id,
                    query_text=f"{data['label']} {data.get('description', '')}",
                    top_k=2,
                )
                if matched:
                    data["source_references"] = [
                        SourceCitation(
                            chunk_id=c.chunk_id,
                            source_type=c.source_type.value
                            if hasattr(c.source_type, "value")
                            else str(c.source_type),
                            filename=c.filename,
                            page=c.page,
                            snippet=re.sub(r"\s+", " ", c.text.strip())[:200],
                        ).model_dump()
                        for c in matched
                    ]
            node = self._node_to_schema(graph, node_id)
            summary[node.state.value] += 1
            nodes.append(node)

        edges = [
            ConceptEdge(
                id=f"e-{u}-{v}",
                source=u,
                target=v,
                label="prerequisite",
                relation="prerequisite",
            )
            for u, v in graph.edges()
        ]
        return GraphResponse(
            workspace_id=workspace_id,
            nodes=nodes,
            edges=edges,
            concept_count=len(nodes),
            is_dag=nx.is_directed_acyclic_graph(graph),
            summary=summary,
        )

    def get_node(self, workspace_id: str, concept_id: str) -> ConceptNode:
        """Return a single ConceptNode, raising KeyError if not present."""
        graph = self.get_or_create_graph(workspace_id)
        if concept_id not in graph:
            raise KeyError(f"Concept '{concept_id}' not found in workspace '{workspace_id}'")
        return self._node_to_schema(graph, concept_id)

    def select_next_concept(self, workspace_id: str) -> tuple[ConceptNode, str]:
        """Select the highest-priority concept to quiz next based on mastery and prerequisites."""
        graph = self.get_or_create_graph(workspace_id)
        topo_nodes = list(nx.topological_sort(graph))

        # 1. Prefer unmastered concepts whose prerequisites are all MASTERED (frontier)
        for node_id in topo_nodes:
            data = graph.nodes[node_id]
            if data["state"] == MasteryState.MASTERED:
                continue
            prereqs = list(graph.predecessors(node_id))
            if all(graph.nodes[p]["state"] == MasteryState.MASTERED for p in prereqs):
                reason = (
                    "Foundational gap ready to build"
                    if not prereqs
                    else "All prerequisites mastered; next concept on learning frontier"
                )
                return self.get_node(workspace_id, node_id), reason

        # 2. Otherwise target the earliest GAP or DEVELOPING node in topological order
        for target_state in (MasteryState.GAP, MasteryState.DEVELOPING):
            for node_id in topo_nodes:
                if graph.nodes[node_id]["state"] == target_state:
                    return (
                        self.get_node(workspace_id, node_id),
                        f"Targeting earliest {target_state.value} prerequisite concept",
                    )

        # 3. All concepts mastered -> review least recently reviewed or lowest score
        lowest_id = min(
            topo_nodes, key=lambda nid: float(graph.nodes[nid]["mastery_score"])
        )
        return (
            self.get_node(workspace_id, lowest_id),
            "All concepts mastered; reinforcing lowest-scoring concept",
        )

    def update_mastery(
        self,
        workspace_id: str,
        concept_id: str,
        score_earned: float,
        is_correct: bool,
        mistake_type: MistakeType = MistakeType.NONE,
    ) -> tuple[float, ConceptNode]:
        """Update concept mastery score & state; return (previous_score, updated_node)."""
        graph = self.get_or_create_graph(workspace_id)
        if concept_id not in graph:
            raise KeyError(f"Concept '{concept_id}' not found in workspace '{workspace_id}'")

        data = graph.nodes[concept_id]
        prev_score = float(data["mastery_score"])
        attempts = int(data.get("attempts_count", 0))
        correct_count = int(data.get("correct_count", 0))

        if is_correct:
            # Move upward proportionally toward 1.0 (faster on initial attempts)
            gain = max(0.25, 0.45 * max(score_earned, 0.7))
            new_score = min(1.0, prev_score + gain * (1.0 - prev_score * 0.5))
            if prev_score < 0.2 and score_earned >= 0.8:
                new_score = max(new_score, 0.50)
            correct_count += 1
        else:
            penalty_map = {
                MistakeType.MISSING_PREREQUISITE: 0.22,
                MistakeType.CONCEPTUAL_MISCONCEPTION: 0.18,
                MistakeType.CARELESS_SLIP: 0.06,
                MistakeType.NONE: 0.12,
            }
            penalty = penalty_map.get(mistake_type, 0.15)
            new_score = max(0.0, prev_score - penalty)

        data["mastery_score"] = round(new_score, 4)
        data["state"] = score_to_mastery_state(new_score)
        data["last_reviewed_at"] = datetime.now(timezone.utc)
        data["attempts_count"] = attempts + 1
        data["correct_count"] = correct_count

        if self._persistence is not None:
            self._persistence.update_mastery(
                workspace_id=workspace_id,
                concept_id=concept_id,
                mastery_score=data["mastery_score"],
                status=data["state"].value,
                last_reviewed_at=data["last_reviewed_at"],
                attempts_count=data["attempts_count"],
                correct_count=data["correct_count"],
            )

        return prev_score, self.get_node(workspace_id, concept_id)

    def find_prerequisite_gaps(
        self, workspace_id: str, concept_id: str
    ) -> list[ConceptNode]:
        """Return upstream prerequisites in topological order that are not MASTERED."""
        graph = self.get_or_create_graph(workspace_id)
        if concept_id not in graph:
            return []

        ancestors = nx.ancestors(graph, concept_id)
        if not ancestors:
            return []

        topo_order = [n for n in nx.topological_sort(graph) if n in ancestors]
        weak_ancestors: list[ConceptNode] = []
        for anc_id in topo_order:
            if graph.nodes[anc_id]["state"] != MasteryState.MASTERED:
                weak_ancestors.append(self.get_node(workspace_id, anc_id))
        return weak_ancestors

    def trigger_backtracking(
        self,
        workspace_id: str,
        concept_id: str,
        mistake_type: MistakeType,
        is_correct: bool,
    ) -> tuple[bool, ConceptNode | None, list[str]]:
        """Determine whether to backtrack to a weak upstream prerequisite.

        Returns (backtrack_triggered, recommended_prerequisite_node, gap_labels).
        """
        if is_correct:
            return False, None, []

        weak_prereqs = self.find_prerequisite_gaps(workspace_id, concept_id)
        if not weak_prereqs:
            return False, None, []

        gap_labels = [node.label for node in weak_prereqs]

        # Backtrack when mistake is Missing Prerequisite or when an upstream GAP exists
        # for a Conceptual Misconception.
        gap_nodes = [n for n in weak_prereqs if n.state == MasteryState.GAP]
        should_backtrack = mistake_type == MistakeType.MISSING_PREREQUISITE or (
            mistake_type == MistakeType.CONCEPTUAL_MISCONCEPTION and bool(gap_nodes)
        )
        if not should_backtrack:
            return False, None, gap_labels

        target = gap_nodes[0] if gap_nodes else weak_prereqs[0]
        return True, target, gap_labels

    # ------------------------------------------------------------------
    # Internal extraction and DAG construction helpers
    # ------------------------------------------------------------------

    def _extract_concepts_deterministic(
        self, chunks: list[IngestedChunk]
    ) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
        """Extract ordered candidate concepts from headings, keyphrases, and frequent terms."""
        candidates: list[str] = []
        seen_slugs: set[str] = set()

        def _add_candidate(raw: str) -> None:
            cleaned = re.sub(r"\s+", " ", raw.strip(" :-•#*0123456789.\t"))
            if len(cleaned) < 3 or len(cleaned) > 60:
                return
            words = cleaned.split()
            if len(words) > 5:
                cleaned = " ".join(words[:4])
            slug = _slugify(cleaned)
            if slug in seen_slugs or slug in _STOPWORDS:
                return
            seen_slugs.add(slug)
            candidates.append(cleaned.title())

        # 1. Markdown headings, numbered topics, or "Topic: ..." lines
        for chunk in chunks:
            for line in chunk.text.splitlines():
                stripped = line.strip()
                if stripped.startswith("#"):
                    _add_candidate(stripped.lstrip("#"))
                elif ":" in stripped and len(stripped.split(":", 1)[0]) <= 45:
                    _add_candidate(stripped.split(":", 1)[0])

        # 2. Capitalized multi-word phrases (e.g., "Chain Rule", "Gradient Descent")
        combined = "\n".join(c.text for c in chunks)
        for phrase in re.findall(r"\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})\b", combined):
            _add_candidate(phrase)

        # 3. Frequent domain terms as fallback
        words = [
            w.lower()
            for w in re.findall(r"\b[a-zA-Z]{4,}\b", combined)
            if w.lower() not in _STOPWORDS
        ]
        for term, _ in Counter(words).most_common(20):
            _add_candidate(term)

        concepts = [
            {
                "concept_id": _slugify(label),
                "label": label,
                "description": self._find_context_sentence(combined, label),
            }
            for label in candidates[:MAX_CONCEPTS]
        ]

        edges: list[dict[str, str]] = []
        for idx in range(len(concepts) - 1):
            edges.append(
                {
                    "source": concepts[idx]["concept_id"],
                    "target": concepts[idx + 1]["concept_id"],
                }
            )
            if idx + 2 < len(concepts) and idx % 3 == 0:
                edges.append(
                    {
                        "source": concepts[idx]["concept_id"],
                        "target": concepts[idx + 2]["concept_id"],
                    }
                )
        return concepts, edges

    @staticmethod
    def _find_context_sentence(text: str, label: str) -> str:
        sentences = re.split(r"(?<=[.!?])\s+|\n+", text)
        low_label = label.lower()
        for sent in sentences:
            if low_label in sent.lower() and len(sent.strip()) > 10:
                return sent.strip()[:180]
        return f"Key learning concept covering {label}."

    def _normalize_to_8_12_connected(
        self,
        raw_concepts: list[dict[str, Any]],
        raw_edges: list[dict[str, Any]],
        combined_text: str,
    ) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
        """Clamp concept count to [8, 12] and ensure valid identifiers."""
        deduped: list[dict[str, str]] = []
        seen: set[str] = set()
        for item in raw_concepts:
            label = str(item.get("label") or item.get("concept_id") or "").strip()
            if not label:
                continue
            cid = _slugify(str(item.get("concept_id") or label))
            if cid in seen:
                continue
            seen.add(cid)
            deduped.append(
                {
                    "concept_id": cid,
                    "label": label,
                    "description": str(
                        item.get("description")
                        or self._find_context_sentence(combined_text, label)
                    ),
                }
            )
            if len(deduped) >= MAX_CONCEPTS:
                break

        # Pad up to MIN_CONCEPTS (8) if source material yielded fewer distinct concepts
        default_idx = 0
        while len(deduped) < MIN_CONCEPTS and default_idx < len(_DEFAULT_CONCEPT_CHAIN):
            label, desc = _DEFAULT_CONCEPT_CHAIN[default_idx]
            cid = _slugify(label)
            if cid not in seen:
                seen.add(cid)
                deduped.append(
                    {"concept_id": cid, "label": label, "description": desc}
                )
            default_idx += 1

        # Normalize edge endpoints to valid concept IDs
        valid_ids = {c["concept_id"] for c in deduped}
        clean_edges = [
            {"source": str(e["source"]), "target": str(e["target"])}
            for e in raw_edges
            if e.get("source") in valid_ids and e.get("target") in valid_ids
        ]
        return deduped, clean_edges

    @staticmethod
    def _match_chunk_citations(
        label: str, chunks: list[IngestedChunk] | None
    ) -> list[dict[str, Any]]:
        if not chunks:
            return []
        tokens = [t for t in re.findall(r"[a-z0-9]{3,}", label.lower()) if t not in _STOPWORDS]
        scored: list[tuple[int, IngestedChunk]] = []
        for chunk in chunks:
            low = chunk.text.lower()
            hits = sum(1 for tok in tokens if tok in low)
            if hits > 0:
                scored.append((hits, chunk))
        scored.sort(key=lambda item: item[0], reverse=True)
        chosen = [c for _, c in scored[:2]] if scored else chunks[:1]
        return [
            SourceCitation(
                chunk_id=c.chunk_id,
                source_type=c.source_type.value
                if hasattr(c.source_type, "value")
                else str(c.source_type),
                filename=c.filename,
                page=c.page,
                snippet=re.sub(r"\s+", " ", c.text.strip())[:200],
            ).model_dump()
            for c in chosen
        ]

    @staticmethod
    def _build_dag_from_spec(
        concepts: list[dict[str, str]],
        edges: list[dict[str, str]],
        previous_nodes: dict[str, dict[str, Any]] | None = None,
        chunks: list[IngestedChunk] | None = None,
    ) -> nx.DiGraph:
        """Build a guaranteed-acyclic, weakly-connected NetworkX DiGraph."""
        graph = nx.DiGraph()
        prev = previous_nodes or {}

        ordered_ids: list[str] = []
        for idx, item in enumerate(concepts):
            cid = item["concept_id"]
            ordered_ids.append(cid)
            old = prev.get(cid, {})
            mastery_score = float(old.get("mastery_score", 0.0))
            desc = item.get("description", "")
            citations = old.get("source_references") or ConceptGraphManager._match_chunk_citations(
                item["label"], chunks
            )
            category = "Foundations" if idx < 3 else ("Synthesis" if idx >= len(concepts) - 2 else "Core Concept")
            graph.add_node(
                cid,
                label=item["label"],
                description=desc,
                learning_summary=desc,
                category=old.get("category") or category,
                source_references=citations,
                mastery_score=mastery_score,
                state=score_to_mastery_state(mastery_score),
                last_reviewed_at=old.get("last_reviewed_at"),
                attempts_count=int(old.get("attempts_count", 0)),
                correct_count=int(old.get("correct_count", 0)),
            )

        # Add prerequisite edges only if they preserve the DAG invariant
        for edge in edges:
            u, v = edge["source"], edge["target"]
            if u in graph and v in graph and u != v and not nx.has_path(graph, v, u):
                graph.add_edge(u, v, relation="prerequisite")

        # Ensure every node participates in a single weakly connected DAG
        if len(ordered_ids) >= 2:
            components = list(nx.weakly_connected_components(graph))
            if len(components) > 1:
                for idx in range(len(ordered_ids) - 1):
                    u, v = ordered_ids[idx], ordered_ids[idx + 1]
                    if not nx.has_path(graph, u, v) and not nx.has_path(graph, v, u):
                        graph.add_edge(u, v, relation="prerequisite")

        return graph
