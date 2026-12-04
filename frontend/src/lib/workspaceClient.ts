import {
  MOCK_FEYNMAN_QUESTIONS,
  MOCK_KNOWLEDGE_GRAPH,
  MOCK_MCQ_QUESTIONS,
  MOCK_VAULT_NOTES,
  MOCK_WORKSPACE_ID,
  buildMockSubmissionResponse,
} from "@/mocks/vyomMockData";
import type {
  KnowledgeGraphResponse,
  QuizMode,
  QuizQuestion,
  QuizSubmissionResponse,
  SourceType,
  VaultNoteDocument,
  WorkspaceUploadResponse,
} from "@/types/vyom";

/**
 * Frontend-only HTTP adapter for Member 3 UI components.
 * Note: Member 4 owns `lib/api.ts`. Once Member 4's shared client and Member 1/2
 * FastAPI endpoints are wired up, responses from `/api/workspace/{id}/*` will be
 * consumed automatically without changing UI components.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL ?? "";

export interface FetchResult<T> {
  data: T;
  isMockFallback: boolean;
  notice?: string;
}

function apiUrl(path: string): string {
  const base = API_BASE.replace(/\/$/, "");
  return `${base}${path}`;
}

export async function fetchWorkspaceGraph(
  workspaceId: string = MOCK_WORKSPACE_ID
): Promise<FetchResult<KnowledgeGraphResponse>> {
  try {
    const res = await fetch(
      apiUrl(`/api/workspace/${encodeURIComponent(workspaceId)}/graph`),
      { cache: "no-store" }
    );
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const json = (await res.json()) as KnowledgeGraphResponse;
    if (!Array.isArray(json.nodes)) {
      throw new Error("Unexpected graph payload");
    }
    return { data: json, isMockFallback: false };
  } catch {
    return {
      data: MOCK_KNOWLEDGE_GRAPH,
      isMockFallback: true,
      notice: "Backend /graph unavailable — showing isolated frontend mock graph.",
    };
  }
}

export async function uploadNoteToWorkspace(
  workspaceId: string = MOCK_WORKSPACE_ID,
  file: File,
  sourceType: SourceType = "handwritten_notes",
  previewUrl: string
): Promise<FetchResult<VaultNoteDocument>> {
  const formData = new FormData();
  formData.append("file", file);
  formData.append("source_type", sourceType);

  try {
    const res = await fetch(
      apiUrl(`/api/workspace/${encodeURIComponent(workspaceId)}/upload`),
      {
        method: "POST",
        body: formData,
      }
    );
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const payload = (await res.json()) as WorkspaceUploadResponse;

    const uploadedDoc: VaultNoteDocument = {
      id: `upload-${Date.now()}`,
      filename: payload.filename || file.name,
      title: (payload.filename || file.name).replace(/\.[^.]+$/, ""),
      source_type: payload.source_type || sourceType,
      page: 1,
      total_pages: 1,
      image_url: previewUrl,
      uploaded_at: "Just now",
      ocr_result: payload.ocr_result ?? {
        raw_text: payload.extracted_preview,
        cleaned_text: payload.extracted_preview,
        latex_expressions: [],
        confidence_score: 0,
        engine_used: "hybrid",
        is_empty: !payload.extracted_preview,
        warnings: payload.warnings ?? [],
      },
      extracted_text: payload.extracted_preview,
      audit_report: payload.audit_report ?? {
        workspace_id: workspaceId,
        missing_concepts: [],
        contradictions: [],
        partially_covered_concepts: [],
        verified_concepts: [],
        summary: "Uploaded and indexed successfully.",
        warnings: payload.warnings ?? [],
      },
      source_references: [],
    };

    return { data: uploadedDoc, isMockFallback: false };
  } catch {
    // Graceful frontend-only preview when Member 1/2 upload endpoint is offline
    const template = MOCK_VAULT_NOTES[0];
    const mockUploaded: VaultNoteDocument = {
      id: `mock-upload-${Date.now()}`,
      filename: file.name,
      title: `${file.name.replace(/\.[^.]+$/, "")} (Local Preview)`,
      source_type: sourceType,
      page: 1,
      total_pages: 1,
      image_url: previewUrl,
      uploaded_at: "Just now",
      ocr_result: {
        ...template.ocr_result,
        warnings: [
          "Backend POST /api/workspace/{id}/upload is offline; displaying local image preview with mock audit output.",
        ],
      },
      extracted_text: template.extracted_text,
      audit_report: {
        ...template.audit_report,
        warnings: [
          "Mock Note Auditor output shown until Member 2's OCR endpoint is connected.",
        ],
      },
      source_references: template.source_references,
    };

    return {
      data: mockUploaded,
      isMockFallback: true,
      notice:
        "Backend /upload unavailable — image previewed locally with mock audit badges.",
    };
  }
}

export async function fetchNextQuizQuestion(
  workspaceId: string = MOCK_WORKSPACE_ID,
  mode: QuizMode,
  conceptId?: string,
  indexHint = 0
): Promise<FetchResult<QuizQuestion>> {
  try {
    const res = await fetch(
      apiUrl(`/api/workspace/${encodeURIComponent(workspaceId)}/quiz/next`),
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode, concept_id: conceptId }),
      }
    );
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const json = (await res.json()) as QuizQuestion;
    if (!json.question_id || !json.prompt) {
      throw new Error("Unexpected quiz question payload");
    }
    return { data: json, isMockFallback: false };
  } catch {
    const pool = mode === "mcq" ? MOCK_MCQ_QUESTIONS : MOCK_FEYNMAN_QUESTIONS;
    const matched = conceptId
      ? pool.find((q) => q.concept_id === conceptId)
      : undefined;
    const selected = matched ?? pool[indexHint % pool.length];
    return {
      data: selected,
      isMockFallback: true,
      notice: "Backend /quiz/next unavailable — using isolated mock question.",
    };
  }
}

export async function submitQuizAnswer(
  workspaceId: string = MOCK_WORKSPACE_ID,
  question: QuizQuestion,
  answer: string
): Promise<FetchResult<QuizSubmissionResponse>> {
  try {
    const res = await fetch(
      apiUrl(`/api/workspace/${encodeURIComponent(workspaceId)}/quiz/submit`),
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question_id: question.question_id,
          concept_id: question.concept_id,
          mode: question.mode,
          answer,
        }),
      }
    );
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const json = (await res.json()) as QuizSubmissionResponse;
    if (typeof json.feedback !== "string") {
      throw new Error("Unexpected quiz submission payload");
    }
    return { data: json, isMockFallback: false };
  } catch {
    return {
      data: buildMockSubmissionResponse(question, answer),
      isMockFallback: true,
      notice:
        "Backend /quiz/submit unavailable — showing mock diagnostic feedback & trace.",
    };
  }
}
