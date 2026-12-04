"""Handwritten Note Auditor: compares student notes against textbook/slide chunks.

Uses Member 1's ReferenceChunkRetriever (and optional ConceptListProvider /
WorkspaceContextProvider) so this module stays completely independent of
ChromaDB, NetworkX, and SQLite implementations.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from dotenv import load_dotenv

from ocr_auditor.interfaces import (
    AuditLLMClient,
    ConceptListProvider,
    ReferenceChunkRetriever,
    WorkspaceContextProvider,
)
from ocr_auditor.schemas import (
    Citation,
    Contradiction,
    IngestedChunk,
    MissingConcept,
    NoteAuditReport,
    PartiallyCoveredConcept,
    SourceType,
    WorkspaceMode,
)

REFERENCE_SOURCE_TYPES = [
    SourceType.TEXTBOOK,
    SourceType.SLIDES,
    SourceType.TYPED_NOTES,
]


class GeminiAuditLLMClient:
    """Optional Gemini client implementing AuditLLMClient via environment variables."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        if not api_key.strip():
            raise ValueError("GEMINI_API_KEY must be non-empty.")
        self.api_key = api_key.strip()
        self.model = model

    @classmethod
    def from_env(cls) -> GeminiAuditLLMClient | None:
        """Create a Gemini client from env vars, or return None if not configured."""
        load_dotenv(override=False)
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            return None
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        return cls(api_key=api_key, model=model)

    def audit_notes(
        self,
        handwritten_text: str,
        reference_chunks: list[IngestedChunk],
        workspace_concepts: list[str],
        mode: WorkspaceMode,
    ) -> dict[str, Any]:
        """Compare handwritten notes against retrieved reference chunks."""
        from google import genai
        from google.genai import types

        formatted_refs = "\n\n".join(
            f"[REF {idx}] source_type={chunk.source_type.value} | "
            f"filename={chunk.filename} | page={chunk.page}\n{chunk.text}"
            for idx, chunk in enumerate(reference_chunks, start=1)
        )
        mode_guidance = (
            "Evaluate against IELTS criteria (Coherence, Lexical Resource, Grammar Range, Task Response) where applicable."
            if mode == WorkspaceMode.IELTS
            else "Evaluate conceptual accuracy, formulas, definitions, and prerequisite logic."
        )

        prompt = (
            "You are an academic Handwritten Note Auditor.\n"
            f"{mode_guidance}\n"
            "Compare the STUDENT HANDWRITTEN NOTES strictly against the provided REFERENCE CHUNKS.\n"
            "Rules:\n"
            "1. ONLY report findings directly supported by the provided REFERENCE CHUNKS.\n"
            "2. NEVER invent textbook facts, filenames, or page numbers.\n"
            "3. Every finding must include: concept, note_evidence, explanation, "
            "filename, page (int), and snippet (short quote from the reference).\n"
            "4. Return strict JSON with keys:\n"
            '   {"missing_concepts": [...], "contradictions": [...], '
            '"partially_covered_concepts": [...], "summary": "..."}\n'
            "   For partially_covered_concepts also include missing_details.\n\n"
            f"WORKSPACE CONCEPTS: {json.dumps(workspace_concepts)}\n\n"
            f"REFERENCE CHUNKS:\n{formatted_refs}\n\n"
            f"STUDENT HANDWRITTEN NOTES:\n{handwritten_text}"
        )

        client = genai.Client(api_key=self.api_key)
        response = client.models.generate_content(
            model=self.model,
            contents=[prompt],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.0,
            ),
        )
        return json.loads(response.text or "{}")


def _parse_positive_int(value: Any) -> int | None:
    """Extract a positive integer page number from LLM output, returning None if invalid."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 1 else None
    match = re.search(r"\d+", str(value))
    if not match:
        return None
    parsed = int(match.group(0))
    return parsed if parsed >= 1 else None


def _resolve_citation(
    raw_item: dict[str, Any], reference_chunks: list[IngestedChunk]
) -> Citation | None:
    """Verify and build a Citation grounded in the retrieved reference chunks."""
    if not reference_chunks:
        return None

    cit_dict = raw_item.get("textbook_citation")
    filename = (
        cit_dict.get("filename") if isinstance(cit_dict, dict) else raw_item.get("filename")
    )
    raw_page = cit_dict.get("page") if isinstance(cit_dict, dict) else raw_item.get("page")
    page_num = _parse_positive_int(raw_page)
    snippet = (
        cit_dict.get("snippet") if isinstance(cit_dict, dict) else raw_item.get("snippet")
    )

    matched_chunk: IngestedChunk | None = None
    if filename is not None and page_num is not None:
        for chunk in reference_chunks:
            if chunk.filename == str(filename) and chunk.page == page_num:
                matched_chunk = chunk
                break

    if matched_chunk is None and filename is not None:
        for chunk in reference_chunks:
            if chunk.filename == str(filename):
                matched_chunk = chunk
                break

    # Fall back to matching by concept keyword in chunk text if needed.
    if matched_chunk is None:
        concept_lower = str(raw_item.get("concept", "")).lower().strip()
        if concept_lower:
            for chunk in reference_chunks:
                if concept_lower in chunk.text.lower():
                    matched_chunk = chunk
                    break

    if matched_chunk is None:
        matched_chunk = reference_chunks[0]

    resolved_snippet = str(snippet or matched_chunk.text[:180]).strip()
    return Citation(
        source_type=matched_chunk.source_type,
        filename=matched_chunk.filename,
        page=matched_chunk.page,
        snippet=resolved_snippet,
    )


def _normalize_severity(value: Any, default: str = "medium") -> str:
    """Normalize severity strings to 'high', 'medium', or 'low'."""
    text = str(value or default).lower().strip()
    if text in {"high", "medium", "low"}:
        return text
    return default


class HandwrittenNoteAuditor:
    """Audits handwritten student notes against grounded textbook/slide chunks."""

    def __init__(
        self,
        retriever: ReferenceChunkRetriever,
        llm_client: AuditLLMClient | None = None,
        concept_provider: ConceptListProvider | None = None,
        workspace_provider: WorkspaceContextProvider | None = None,
        allow_env_gemini: bool = True,
    ) -> None:
        self.retriever = retriever
        self.llm_client = llm_client
        self.concept_provider = concept_provider
        self.workspace_provider = workspace_provider
        self.allow_env_gemini = allow_env_gemini

    def _gather_reference_chunks(
        self,
        workspace_id: str,
        note_chunks: list[IngestedChunk],
        concepts: list[str],
        top_k_per_query: int,
    ) -> list[IngestedChunk]:
        """Retrieve unique reference chunks across note segments and known concepts."""
        queries = [chunk.text[:400] for chunk in note_chunks if chunk.text.strip()]
        if concepts:
            queries.append(", ".join(concepts[:12]))

        unique_chunks: dict[str, IngestedChunk] = {}
        for query in queries:
            hits = self.retriever.query_reference_chunks(
                workspace_id=workspace_id,
                query_text=query,
                source_types=REFERENCE_SOURCE_TYPES,
                top_k=top_k_per_query,
            )
            for hit in hits:
                if hit.source_type in REFERENCE_SOURCE_TYPES:
                    unique_chunks[hit.chunk_id] = hit

        return list(unique_chunks.values())

    def audit(
        self,
        workspace_id: str,
        handwritten_chunks: list[IngestedChunk],
        top_k_per_query: int = 5,
    ) -> NoteAuditReport:
        """Compare handwritten chunks with workspace reference material."""
        warnings: list[str] = []
        note_text = "\n\n".join(
            c.text.strip() for c in handwritten_chunks if c.text.strip()
        ).strip()

        if not note_text:
            warnings.append(
                "Handwritten notes contain no readable text; audit skipped."
            )
            return NoteAuditReport(
                workspace_id=workspace_id,
                summary="Audit could not run because the handwritten notes were empty.",
                warnings=warnings,
            )

        concepts = (
            self.concept_provider.get_workspace_concepts(workspace_id)
            if self.concept_provider is not None
            else []
        )
        mode = (
            self.workspace_provider.get_workspace_mode(workspace_id)
            if self.workspace_provider is not None
            else WorkspaceMode.STEM
        )

        reference_chunks = self._gather_reference_chunks(
            workspace_id=workspace_id,
            note_chunks=handwritten_chunks,
            concepts=concepts,
            top_k_per_query=top_k_per_query,
        )

        # Never invent audit findings when no textbook/slides exist to compare against.
        if not reference_chunks:
            warnings.append(
                "No textbook or slide reference chunks were found for this workspace; "
                "upload reference materials before auditing notes."
            )
            return NoteAuditReport(
                workspace_id=workspace_id,
                summary="No reference material available to audit handwritten notes against.",
                warnings=warnings,
            )

        active_llm = self.llm_client
        if active_llm is None and self.allow_env_gemini:
            active_llm = GeminiAuditLLMClient.from_env()

        if active_llm is None:
            warnings.append(
                "Audit LLM client is not configured (missing GEMINI_API_KEY); "
                "cannot perform semantic note comparison."
            )
            return NoteAuditReport(
                workspace_id=workspace_id,
                summary="Reference material was retrieved, but no audit LLM client is configured.",
                warnings=warnings,
            )

        try:
            raw_report = active_llm.audit_notes(
                handwritten_text=note_text,
                reference_chunks=reference_chunks,
                workspace_concepts=concepts,
                mode=mode,
            )
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Audit LLM call failed: {exc}")
            return NoteAuditReport(
                workspace_id=workspace_id,
                summary="Note audit could not be completed due to an LLM error.",
                warnings=warnings,
            )

        if not isinstance(raw_report, dict):
            warnings.append("Audit LLM returned an unexpected non-object response.")
            return NoteAuditReport(
                workspace_id=workspace_id,
                summary="Note audit could not be parsed from LLM output.",
                warnings=warnings,
            )

        missing_concepts: list[MissingConcept] = []
        for item in raw_report.get("missing_concepts", []) or []:
            if not isinstance(item, dict) or not item.get("concept"):
                continue
            missing_concepts.append(
                MissingConcept(
                    concept=str(item["concept"]).strip(),
                    note_evidence=str(
                        item.get("note_evidence")
                        or "Not mentioned in student handwritten notes."
                    ).strip(),
                    severity=_normalize_severity(item.get("severity"), "medium"),
                    explanation=str(item.get("explanation", "")).strip(),
                    textbook_citation=_resolve_citation(item, reference_chunks),
                )
            )

        contradictions: list[Contradiction] = []
        for item in raw_report.get("contradictions", []) or []:
            if not isinstance(item, dict) or not item.get("concept"):
                continue
            contradictions.append(
                Contradiction(
                    concept=str(item["concept"]).strip(),
                    note_evidence=str(item.get("note_evidence", "")).strip(),
                    explanation=str(item.get("explanation", "")).strip(),
                    severity=_normalize_severity(item.get("severity"), "high"),
                    textbook_citation=_resolve_citation(item, reference_chunks),
                )
            )

        partially_covered: list[PartiallyCoveredConcept] = []
        for item in raw_report.get("partially_covered_concepts", []) or []:
            if not isinstance(item, dict) or not item.get("concept"):
                continue
            missing_details = str(item.get("missing_details", "")).strip()
            explanation = str(item.get("explanation") or missing_details).strip()
            partially_covered.append(
                PartiallyCoveredConcept(
                    concept=str(item["concept"]).strip(),
                    note_evidence=str(item.get("note_evidence", "")).strip(),
                    missing_details=missing_details,
                    explanation=explanation,
                    textbook_citation=_resolve_citation(item, reference_chunks),
                )
            )

        summary = str(raw_report.get("summary", "")).strip()
        if not summary:
            summary = (
                f"Found {len(missing_concepts)} missing concept(s), "
                f"{len(contradictions)} contradiction(s), and "
                f"{len(partially_covered)} partially covered concept(s)."
            )

        return NoteAuditReport(
            workspace_id=workspace_id,
            missing_concepts=missing_concepts,
            contradictions=contradictions,
            partially_covered_concepts=partially_covered,
            summary=summary,
            warnings=warnings,
        )
