"""Framework-agnostic adapters for Member 2's two workspace endpoints.

When Member 1 creates the shared FastAPI app, thin route handlers for:
- POST /api/workspace/{id}/upload
- GET  /api/workspace/{id}/revision-plan
can delegate directly to `handle_workspace_upload` and `handle_revision_plan`
without rewriting any ingestion, OCR, auditing, or revision-radar logic.
"""

from __future__ import annotations

from datetime import datetime

from ocr_auditor.auditor import REFERENCE_SOURCE_TYPES, HandwrittenNoteAuditor
from ocr_auditor.ingestion import ingest_file
from ocr_auditor.interfaces import (
    AuditLLMClient,
    ChunkIndexWriter,
    ConceptGraphUpdater,
    ConceptListProvider,
    MasteryStateProvider,
    MaterialPersistenceProvider,
    ReferenceChunkRetriever,
    StudyGuideLLMClient,
    VisionOCRClient,
    WorkspaceContextProvider,
)
from ocr_auditor.revision_radar import RevisionRadar, RevisionRadarConfig
from ocr_auditor.schemas import (
    NoteAuditReport,
    RevisionPlanResponse,
    SourceType,
    WorkspaceUploadResponse,
)


def handle_workspace_upload(
    workspace_id: str,
    file_bytes: bytes,
    filename: str,
    source_type: SourceType | None = None,
    chunk_writer: ChunkIndexWriter | None = None,
    graph_updater: ConceptGraphUpdater | None = None,
    retriever: ReferenceChunkRetriever | None = None,
    concept_provider: ConceptListProvider | None = None,
    workspace_provider: WorkspaceContextProvider | None = None,
    material_persistence: MaterialPersistenceProvider | None = None,
    vision_client: VisionOCRClient | None = None,
    audit_llm_client: AuditLLMClient | None = None,
    allow_env_gemini: bool = True,
) -> WorkspaceUploadResponse:
    """Orchestrate Member 2's upload pipeline and delegate persistence to Member 1/4."""
    ingestion_res = ingest_file(
        file_bytes=file_bytes,
        filename=filename,
        workspace_id=workspace_id,
        source_type=source_type,
        vision_client=vision_client,
        allow_env_gemini=allow_env_gemini,
    )
    warnings = list(ingestion_res.warnings)

    if ingestion_res.chunks and chunk_writer is not None:
        chunk_writer.index_chunks(workspace_id, ingestion_res.chunks)
    elif ingestion_res.chunks and chunk_writer is None:
        warnings.append("ChunkIndexWriter not wired yet; chunks were not indexed in ChromaDB.")

    if ingestion_res.chunks and graph_updater is not None:
        should_update_graph = True
        if ingestion_res.source_type == SourceType.HANDWRITTEN_NOTES and retriever is not None:
            # Preserve an existing textbook/slides concept DAG instead of replacing it
            # with concepts extracted solely from a student's handwritten note.
            existing_refs = retriever.query_reference_chunks(
                workspace_id=workspace_id,
                query_text=ingestion_res.extracted_preview or "concepts",
                source_types=REFERENCE_SOURCE_TYPES,
                top_k=1,
            )
            if existing_refs:
                should_update_graph = False
        if should_update_graph:
            graph_updater.update_from_chunks(workspace_id, ingestion_res.chunks)

    audit_report: NoteAuditReport | None = None
    if ingestion_res.source_type == SourceType.HANDWRITTEN_NOTES:
        if retriever is not None:
            auditor = HandwrittenNoteAuditor(
                retriever=retriever,
                llm_client=audit_llm_client,
                concept_provider=concept_provider,
                workspace_provider=workspace_provider,
                allow_env_gemini=allow_env_gemini,
            )
            audit_report = auditor.audit(workspace_id, ingestion_res.chunks)
            warnings.extend(audit_report.warnings)
        else:
            warnings.append(
                "ReferenceChunkRetriever not wired yet; Handwritten Note Auditor skipped."
            )

    if material_persistence is not None:
        material_persistence.save_material_record(
            workspace_id=workspace_id,
            filename=ingestion_res.filename,
            source_type=ingestion_res.source_type,
            extracted_preview=ingestion_res.extracted_preview,
            audit_report=audit_report,
        )

    return WorkspaceUploadResponse(
        workspace_id=workspace_id,
        filename=ingestion_res.filename,
        source_type=ingestion_res.source_type,
        extracted_preview=ingestion_res.extracted_preview,
        chunk_count=len(ingestion_res.chunks),
        ocr_result=ingestion_res.ocr_result,
        audit_report=audit_report,
        warnings=warnings,
    )


def handle_revision_plan(
    workspace_id: str,
    mastery_provider: MasteryStateProvider,
    retriever: ReferenceChunkRetriever,
    workspace_provider: WorkspaceContextProvider | None = None,
    study_guide_llm: StudyGuideLLMClient | None = None,
    config: RevisionRadarConfig | None = None,
    allow_env_gemini: bool = True,
    now: datetime | None = None,
) -> RevisionPlanResponse:
    """Orchestrate Member 2's revision-plan endpoint logic via teammate interfaces."""
    radar = RevisionRadar(
        mastery_provider=mastery_provider,
        retriever=retriever,
        workspace_provider=workspace_provider,
        study_guide_llm=study_guide_llm,
        config=config,
        allow_env_gemini=allow_env_gemini,
    )
    return radar.build_revision_plan(workspace_id=workspace_id, now=now)
