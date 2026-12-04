"""Forgetting-Curve Revision Radar (Member 2 revision-plan logic & adapter).

Reads concept mastery, review timestamps, and prerequisite relationships from
Member 1 / Member 4 via interfaces (without owning SQLite or NetworkX) and
builds a prioritized study plan grounded in ChromaDB citations.
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass
from datetime import datetime, timezone

from dotenv import load_dotenv

from ocr_auditor.auditor import REFERENCE_SOURCE_TYPES
from ocr_auditor.interfaces import (
    MasteryStateProvider,
    ReferenceChunkRetriever,
    StudyGuideLLMClient,
    WorkspaceContextProvider,
)
from ocr_auditor.schemas import (
    Citation,
    ConceptMasteryRecord,
    IngestedChunk,
    RevisionPlanItem,
    RevisionPlanResponse,
    WorkspaceMode,
)


@dataclass(frozen=True)
class RevisionRadarConfig:
    """Parameters controlling forgetting-curve decay and prioritization."""

    half_life_days: float = 7.0
    prerequisite_gap_threshold: float = 0.6
    unreviewed_penalty_days: float = 14.0
    max_items: int = 8
    citations_per_concept: int = 3


class GeminiStudyGuideLLMClient:
    """Optional Gemini client for synthesizing concise RAG study guides."""

    def __init__(self, api_key: str, model: str = "gemini-2.5-flash") -> None:
        if not api_key.strip():
            raise ValueError("GEMINI_API_KEY must be non-empty.")
        self.api_key = api_key.strip()
        self.model = model

    @classmethod
    def from_env(cls) -> GeminiStudyGuideLLMClient | None:
        """Build client from environment variables, or return None if unconfigured."""
        load_dotenv(override=False)
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key:
            return None
        model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip() or "gemini-2.5-flash"
        return cls(api_key=api_key, model=model)

    def generate_study_guide(
        self,
        concept_label: str,
        missing_prerequisites: list[str],
        reference_chunks: list[IngestedChunk],
        mode: WorkspaceMode,
    ) -> str:
        """Create a short, citation-grounded rescue study guide."""
        from google import genai
        from google.genai import types

        refs = "\n\n".join(
            f"[{c.filename} p.{c.page}] {c.text}" for c in reference_chunks
        )
        prereq_note = (
            f"Missing prerequisites to review first: {', '.join(missing_prerequisites)}."
            if missing_prerequisites
            else "No missing prerequisites."
        )
        prompt = (
            f"Create a concise 3-bullet revision rescue guide for '{concept_label}' "
            f"(mode: {mode.value}).\n{prereq_note}\n"
            "Use ONLY the provided reference snippets and include inline citations like (filename p. X).\n\n"
            f"REFERENCES:\n{refs}"
        )
        client = genai.Client(api_key=self.api_key)
        response = client.models.generate_content(
            model=self.model,
            contents=[prompt],
            config=types.GenerateContentConfig(temperature=0.2),
        )
        return (response.text or "").strip()


def compute_decayed_mastery(
    mastery_score: float,
    last_reviewed_at: datetime | None,
    now: datetime,
    config: RevisionRadarConfig,
) -> tuple[float, float | None]:
    """Apply exponential forgetting-curve decay to a concept's mastery score.

    Returns:
        (decayed_mastery, days_since_review)
    """
    clamped_mastery = max(0.0, min(1.0, mastery_score))
    if last_reviewed_at is None:
        # Unreviewed concepts receive a gentle decay factor based on penalty window.
        decay_lambda = math.log(2.0) / max(0.1, config.half_life_days)
        decayed = clamped_mastery * math.exp(-decay_lambda * config.unreviewed_penalty_days)
        return round(decayed, 4), None

    review_dt = (
        last_reviewed_at.replace(tzinfo=timezone.utc)
        if last_reviewed_at.tzinfo is None
        else last_reviewed_at.astimezone(timezone.utc)
    )
    now_utc = (
        now.replace(tzinfo=timezone.utc)
        if now.tzinfo is None
        else now.astimezone(timezone.utc)
    )
    elapsed_days = max(0.0, (now_utc - review_dt).total_seconds() / 86400.0)
    decay_lambda = math.log(2.0) / max(0.1, config.half_life_days)
    decayed = clamped_mastery * math.exp(-decay_lambda * elapsed_days)
    return round(decayed, 4), round(elapsed_days, 2)


def _build_extractive_study_guide(
    concept_label: str,
    missing_prerequisites: list[str],
    reference_chunks: list[IngestedChunk],
) -> str:
    """Create a deterministic, grounded study summary when no LLM is configured."""
    lines: list[str] = []
    if missing_prerequisites:
        lines.append(
            f"Review prerequisites first: {', '.join(missing_prerequisites)}."
        )
    if reference_chunks:
        for chunk in reference_chunks[:2]:
            snippet = chunk.text.strip().replace("\n", " ")
            if len(snippet) > 160:
                snippet = snippet[:157].rstrip() + "..."
            lines.append(f"- ({chunk.filename} p. {chunk.page}): {snippet}")
    else:
        lines.append(
            f"No reference chunks indexed yet for '{concept_label}'; upload textbook or slides."
        )
    return "\n".join(lines)


class RevisionRadar:
    """Generates a prioritized revision plan using teammate-owned mastery & RAG services."""

    def __init__(
        self,
        mastery_provider: MasteryStateProvider,
        retriever: ReferenceChunkRetriever,
        workspace_provider: WorkspaceContextProvider | None = None,
        study_guide_llm: StudyGuideLLMClient | None = None,
        config: RevisionRadarConfig | None = None,
        allow_env_gemini: bool = True,
    ) -> None:
        self.mastery_provider = mastery_provider
        self.retriever = retriever
        self.workspace_provider = workspace_provider
        self.study_guide_llm = study_guide_llm
        self.config = config or RevisionRadarConfig()
        self.allow_env_gemini = allow_env_gemini

    def build_revision_plan(
        self,
        workspace_id: str,
        now: datetime | None = None,
    ) -> RevisionPlanResponse:
        """Compute time-decayed priorities and grounded study guides for a workspace."""
        current_time = now or datetime.now(timezone.utc)
        warnings: list[str] = []
        mode = (
            self.workspace_provider.get_workspace_mode(workspace_id)
            if self.workspace_provider is not None
            else WorkspaceMode.STEM
        )

        records = self.mastery_provider.get_concept_mastery_records(workspace_id)
        if not records:
            warnings.append(
                "No concept mastery records found for this workspace yet."
            )
            return RevisionPlanResponse(
                workspace_id=workspace_id,
                mode=mode,
                items=[],
                summary="No concepts available to build a revision plan.",
                warnings=warnings,
            )

        # Precompute decayed mastery for every concept so we can inspect prerequisites.
        decayed_by_id: dict[str, tuple[ConceptMasteryRecord, float, float | None]] = {}
        for rec in records:
            decayed, days = compute_decayed_mastery(
                rec.mastery_score, rec.last_reviewed_at, current_time, self.config
            )
            decayed_by_id[rec.concept_id] = (rec, decayed, days)

        active_llm = self.study_guide_llm
        if active_llm is None and self.allow_env_gemini:
            active_llm = GeminiStudyGuideLLMClient.from_env()

        scored_items: list[RevisionPlanItem] = []
        for rec, decayed, days_since in decayed_by_id.values():
            missing_prereqs: list[str] = []
            for prereq_id in rec.prerequisite_ids:
                prereq_entry = decayed_by_id.get(prereq_id)
                if prereq_entry is None:
                    continue
                prereq_rec, prereq_decayed, _ = prereq_entry
                if (
                    prereq_rec.status == "gap"
                    or prereq_decayed < self.config.prerequisite_gap_threshold
                ):
                    missing_prereqs.append(prereq_rec.label)

            # Higher priority when mastery is low, forgotten over time, or prereqs are weak.
            status_bonus = 15.0 if rec.status == "gap" else (5.0 if rec.status == "developing" else 0.0)
            priority = (
                (1.0 - decayed) * 100.0
                + len(missing_prereqs) * 15.0
                + status_bonus
            )

            ref_chunks = self.retriever.query_reference_chunks(
                workspace_id=workspace_id,
                query_text=rec.label,
                source_types=REFERENCE_SOURCE_TYPES,
                top_k=self.config.citations_per_concept,
            )
            citations = [
                Citation(
                    source_type=chunk.source_type,
                    filename=chunk.filename,
                    page=chunk.page,
                    snippet=chunk.text[:180].strip(),
                )
                for chunk in ref_chunks
            ]

            guide = ""
            if active_llm is not None and ref_chunks:
                try:
                    guide = active_llm.generate_study_guide(
                        concept_label=rec.label,
                        missing_prerequisites=missing_prereqs,
                        reference_chunks=ref_chunks,
                        mode=mode,
                    )
                except Exception as exc:  # noqa: BLE001
                    warnings.append(
                        f"Study guide generation fell back to extractive summary for '{rec.label}': {exc}"
                    )

            if not guide:
                guide = _build_extractive_study_guide(
                    rec.label, missing_prereqs, ref_chunks
                )

            scored_items.append(
                RevisionPlanItem(
                    concept_id=rec.concept_id,
                    label=rec.label,
                    priority_score=round(priority, 2),
                    decayed_mastery=decayed,
                    status=rec.status,
                    missing_prerequisites=missing_prereqs,
                    days_since_review=days_since,
                    study_guide=guide,
                    citations=citations,
                )
            )

        scored_items.sort(key=lambda item: item.priority_score, reverse=True)
        top_items = scored_items[: self.config.max_items]
        top_names = ", ".join(item.label for item in top_items[:3])
        summary = f"Top priority concepts for revision: {top_names}."

        return RevisionPlanResponse(
            workspace_id=workspace_id,
            mode=mode,
            items=top_items,
            summary=summary,
            warnings=warnings,
        )
