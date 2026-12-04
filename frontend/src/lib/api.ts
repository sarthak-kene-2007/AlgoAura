/**
 * Typed API client for Vyom AI's 5 locked backend endpoints + workspace persistence controls.
 *
 * - Base URL comes from NEXT_PUBLIC_API_URL or NEXT_PUBLIC_API_BASE_URL (default: http://localhost:8000).
 * - Set NEXT_PUBLIC_USE_MOCKS=true to return local JSON from frontend/src/mocks/*.json.
 * - Automatically falls back to mode-appropriate mock JSON if a backend request fails.
 */

import stemGraphMock from "../mocks/graph.json";
import stemQuizNextFeynmanMock from "../mocks/quiz_next_feynman.json";
import stemQuizNextMock from "../mocks/quiz_next.json";
import stemQuizSubmitMock from "../mocks/quiz_submit.json";
import stemRevisionPlanMock from "../mocks/revision_plan.json";
import stemUploadMock from "../mocks/upload.json";

import ieltsGraphMock from "../mocks/ielts_graph.json";
import ieltsQuizNextMock from "../mocks/ielts_quiz_next.json";
import ieltsQuizSubmitMock from "../mocks/ielts_quiz_submit.json";
import ieltsRevisionPlanMock from "../mocks/ielts_revision_plan.json";
import ieltsUploadMock from "../mocks/ielts_upload.json";

import type {
  Citation,
  KnowledgeGraphResponse,
  MasteryStatus,
} from "../types/vyom";

export type WorkspaceMode = "stem" | "ielts";
export type ConceptStatus = "GAP" | "DEVELOPING" | "MASTERED";
export type QuestionType = "mcq" | "feynman";
export type MistakeType =
  | "missing_prerequisite"
  | "conceptual_misconception"
  | "careless_slip"
  | null;

// ---------------------------------------------------------------------------
// 1. POST /api/workspace/{id}/upload
// ---------------------------------------------------------------------------
export interface MissingConceptFinding {
  concept_id: string;
  concept_label: string;
  severity?: string;
  message: string;
  citation: string;
}

export interface ContradictionFinding {
  concept_id: string;
  concept_label: string;
  student_claim: string;
  authoritative_claim: string;
  message: string;
  citation: string;
}

export interface UploadResponse {
  workspace_id?: string;
  filename?: string;
  source_type?: "pdf" | "pptx" | "typed" | "handwritten";
  extracted_preview: string;
  missing_concepts: MissingConceptFinding[];
  contradictions: ContradictionFinding[];
}

// ---------------------------------------------------------------------------
// 2. GET /api/workspace/{id}/graph
// ---------------------------------------------------------------------------
export interface GraphNode {
  id: string;
  label: string;
  mastery_score: number;
  status: ConceptStatus;
  sources: string[];
}

export interface GraphEdge {
  source: string;
  target: string;
}

export interface GraphResponse {
  nodes: GraphNode[];
  edges: GraphEdge[];
}

// ---------------------------------------------------------------------------
// 3. POST /api/workspace/{id}/quiz/next
// ---------------------------------------------------------------------------
export interface QuizNextRequest {
  focus_concept_id?: string;
}

export interface QuizNextResponse {
  question_id: string;
  concept_id: string;
  difficulty: string;
  type: QuestionType;
  question: string;
  options?: string[] | null;
  agent_thought: string;
}

// ---------------------------------------------------------------------------
// 4. POST /api/workspace/{id}/quiz/submit
// ---------------------------------------------------------------------------
export interface QuizSubmitRequest {
  question_id: string;
  answer: string;
}

export interface NextConceptSuggestion {
  id: string;
  label: string;
  reason?: string;
}

export interface QuizSubmitResponse {
  is_correct: boolean;
  mistake_type: MistakeType;
  missing_prerequisite_id?: string | null;
  explanation_with_citations: string;
  updated_graph: GraphResponse;
  next_concept: NextConceptSuggestion | null;
  agent_thought: string;
}

// ---------------------------------------------------------------------------
// 5. GET /api/workspace/{id}/revision-plan
// ---------------------------------------------------------------------------
export interface WeakConceptItem {
  concept_id: string;
  label: string;
  status: ConceptStatus;
  mastery_score: number;
  decay_risk?: string;
  priority: number;
  unlocks?: string[];
}

export interface MissingPrerequisiteItem {
  blocked_concept_id: string;
  blocked_concept_label: string;
  prerequisite_id: string;
  prerequisite_label: string;
  why_it_matters: string;
}

export interface StudyGuideStep {
  step: number;
  title: string;
  action: string;
  citation: string;
}

export interface RevisionPlanResponse {
  workspace_id: string;
  student?: string;
  mode?: WorkspaceMode;
  estimated_rescue_minutes?: number;
  prioritized_weak_concepts: WeakConceptItem[];
  missing_prerequisites: MissingPrerequisiteItem[];
  study_guide: StudyGuideStep[];
}

// ---------------------------------------------------------------------------
// Sample Workspace & Mode Persistence Responses
// ---------------------------------------------------------------------------
export interface SampleWorkspaceResponse {
  workspace_id: string;
  name: string;
  mode: WorkspaceMode;
  student: string;
  concepts_count: number;
  materials_count: number;
  available_workspaces: Record<WorkspaceMode, string>;
  from_mock?: boolean;
}

export interface WorkspaceSummary {
  id: string;
  name: string;
  mode: WorkspaceMode;
  created_at: string;
}

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(`Vyom AI API Error (${status}): ${detail}`);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }
}

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://localhost:8000"
).replace(/\/$/, "");

export function isMocksEnabled(): boolean {
  return process.env.NEXT_PUBLIC_USE_MOCKS === "true";
}

function inferMode(
  workspaceId: string,
  explicitMode?: WorkspaceMode
): WorkspaceMode {
  if (explicitMode) return explicitMode;
  return workspaceId.toLowerCase().includes("ielts") ? "ielts" : "stem";
}

function normalizeStatus(raw: string): MasteryStatus {
  const low = raw.toLowerCase();
  if (low === "mastered") return "mastered";
  if (low === "developing") return "developing";
  return "gap";
}

function toAppGraph(
  workspaceId: string,
  raw: GraphResponse | KnowledgeGraphResponse
): KnowledgeGraphResponse {
  const edges = (raw.edges || []).map((e, idx) => ({
    id: "id" in e && e.id ? e.id : `e-${e.source}-${e.target}-${idx}`,
    source: e.source,
    target: e.target,
    label: "label" in e ? e.label : "prerequisite",
  }));

  const nodes = (raw.nodes || []).map((node) => {
    const prereqIds =
      "prerequisite_ids" in node && Array.isArray(node.prerequisite_ids)
        ? node.prerequisite_ids
        : edges.filter((e) => e.target === node.id).map((e) => e.source);

    const sourceRefs: Citation[] =
      "source_references" in node && Array.isArray(node.source_references)
        ? node.source_references
        : ("sources" in node && Array.isArray(node.sources)
            ? node.sources
            : []
          ).map((src) => ({
            source_type: src.includes(".pptx")
              ? "slides"
              : src.includes(".jpg") || src.includes(".png")
                ? "handwritten_notes"
                : src.includes(".txt")
                  ? "typed_notes"
                  : "textbook",
            filename: src,
            page: 1,
            snippet: `${node.label} — referenced in ${src}`,
          }));

    return {
      id: node.id,
      label: node.label,
      status: normalizeStatus(String(node.status)),
      mastery_score: Number(node.mastery_score ?? 0),
      category: "category" in node ? node.category : "Core Concept",
      prerequisite_ids: prereqIds,
      source_references: sourceRefs,
      learning_summary:
        "learning_summary" in node && node.learning_summary
          ? node.learning_summary
          : `${node.label} mastery is ${Math.round(Number(node.mastery_score ?? 0) * 100)}%.`,
      last_reviewed_at:
        "last_reviewed_at" in node ? node.last_reviewed_at : null,
    };
  });

  return {
    workspace_id: workspaceId,
    nodes,
    edges,
  };
}

async function requestWithFallback<T>(
  path: string,
  init: RequestInit,
  getMock: () => T
): Promise<T> {
  if (isMocksEnabled()) {
    return getMock();
  }

  try {
    const response = await fetch(`${API_BASE_URL}${path}`, init);
    if (!response.ok) {
      const errorText = await response.text().catch(() => response.statusText);
      throw new ApiError(response.status, errorText || "Request failed");
    }
    return (await response.json()) as T;
  } catch (error) {
    console.warn(
      `[Vyom AI] Request to ${path} failed; falling back to local mock data.`,
      error
    );
    return getMock();
  }
}

export const vyomApi = {
  /**
   * 1. POST /api/workspace/{id}/upload (multipart: PDF / PPTX / Image)
   */
  uploadMaterial(
    workspaceId: string,
    file: File,
    mode?: WorkspaceMode
  ): Promise<UploadResponse> {
    const formData = new FormData();
    formData.append("file", file);
    const resolvedMode = inferMode(workspaceId, mode);

    return requestWithFallback<UploadResponse>(
      `/api/workspace/${encodeURIComponent(workspaceId)}/upload`,
      { method: "POST", body: formData },
      () =>
        (resolvedMode === "ielts"
          ? ieltsUploadMock
          : stemUploadMock) as UploadResponse
    );
  },

  /**
   * 2. GET /api/workspace/{id}/graph
   */
  getGraph(workspaceId: string, mode?: WorkspaceMode): Promise<GraphResponse> {
    const resolvedMode = inferMode(workspaceId, mode);
    return requestWithFallback<GraphResponse>(
      `/api/workspace/${encodeURIComponent(workspaceId)}/graph`,
      { method: "GET", cache: "no-store" },
      () =>
        (resolvedMode === "ielts"
          ? ieltsGraphMock
          : stemGraphMock) as GraphResponse
    );
  },

  /**
   * Fetch graph normalized for Member 3's React Flow KnowledgeGraphView, with mock indicator.
   */
  async fetchGraphForApp(
    workspaceId: string,
    mode?: WorkspaceMode
  ): Promise<{ data: KnowledgeGraphResponse; isMockFallback: boolean }> {
    const resolvedMode = inferMode(workspaceId, mode);
    const mockRaw = (
      resolvedMode === "ielts" ? ieltsGraphMock : stemGraphMock
    ) as GraphResponse;

    if (isMocksEnabled()) {
      return {
        data: toAppGraph(workspaceId, mockRaw),
        isMockFallback: true,
      };
    }

    try {
      const res = await fetch(
        `${API_BASE_URL}/api/workspace/${encodeURIComponent(workspaceId)}/graph`,
        { method: "GET", cache: "no-store" }
      );
      if (!res.ok) {
        throw new ApiError(res.status, res.statusText);
      }
      const json = (await res.json()) as KnowledgeGraphResponse | GraphResponse;
      return {
        data: toAppGraph(workspaceId, json),
        isMockFallback: false,
      };
    } catch {
      return {
        data: toAppGraph(workspaceId, mockRaw),
        isMockFallback: true,
      };
    }
  },

  /**
   * 3. POST /api/workspace/{id}/quiz/next
   */
  getNextQuiz(
    workspaceId: string,
    body: QuizNextRequest = {},
    mode?: WorkspaceMode
  ): Promise<QuizNextResponse> {
    const resolvedMode = inferMode(workspaceId, mode);
    return requestWithFallback<QuizNextResponse>(
      `/api/workspace/${encodeURIComponent(workspaceId)}/quiz/next`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      },
      () => {
        if (resolvedMode === "ielts") {
          return ieltsQuizNextMock as QuizNextResponse;
        }
        if (body.focus_concept_id === "c-chain-rule") {
          return stemQuizNextFeynmanMock as QuizNextResponse;
        }
        return stemQuizNextMock as QuizNextResponse;
      }
    );
  },

  /**
   * 4. POST /api/workspace/{id}/quiz/submit
   */
  submitQuiz(
    workspaceId: string,
    body: QuizSubmitRequest,
    mode?: WorkspaceMode
  ): Promise<QuizSubmitResponse> {
    const resolvedMode = inferMode(workspaceId, mode);
    return requestWithFallback<QuizSubmitResponse>(
      `/api/workspace/${encodeURIComponent(workspaceId)}/quiz/submit`,
      {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      },
      () =>
        (resolvedMode === "ielts"
          ? ieltsQuizSubmitMock
          : stemQuizSubmitMock) as QuizSubmitResponse
    );
  },

  /**
   * 5. GET /api/workspace/{id}/revision-plan
   */
  getRevisionPlan(
    workspaceId: string,
    mode?: WorkspaceMode
  ): Promise<RevisionPlanResponse> {
    const resolvedMode = inferMode(workspaceId, mode);
    return requestWithFallback<RevisionPlanResponse>(
      `/api/workspace/${encodeURIComponent(workspaceId)}/revision-plan`,
      { method: "GET", cache: "no-store" },
      () =>
        (resolvedMode === "ielts"
          ? ieltsRevisionPlanMock
          : stemRevisionPlanMock) as RevisionPlanResponse
    );
  },

  /**
   * Safety net: POST /api/workspace/sample/load
   */
  async loadSampleWorkspace(
    mode: WorkspaceMode = "stem"
  ): Promise<SampleWorkspaceResponse> {
    const buildMockSample = (): SampleWorkspaceResponse => ({
      workspace_id: mode === "ielts" ? "ws-alex-ielts" : "ws-alex-stem",
      name:
        mode === "ielts"
          ? "Alex — IELTS Academic Writing Task 2"
          : "Alex — ML Backpropagation & Gradient Descent",
      mode,
      student: "Alex",
      concepts_count: mode === "ielts" ? 9 : 10,
      materials_count: mode === "ielts" ? 3 : 4,
      available_workspaces: {
        stem: "ws-alex-stem",
        ielts: "ws-alex-ielts",
      },
      from_mock: true,
    });

    if (isMocksEnabled()) {
      return buildMockSample();
    }

    try {
      const response = await fetch(
        `${API_BASE_URL}/api/workspace/sample/load`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mode }),
        }
      );
      if (!response.ok) {
        const errorText = await response.text().catch(() => response.statusText);
        throw new ApiError(response.status, errorText || "Failed to load sample");
      }
      const data = (await response.json()) as SampleWorkspaceResponse;
      return { ...data, from_mock: false };
    } catch (error) {
      console.warn(
        "[Vyom AI] /api/workspace/sample/load unreachable; activating local sample workspace.",
        error
      );
      return buildMockSample();
    }
  },

  /**
   * Persist STEM / IELTS mode on the workspace in SQLite when backend is online.
   */
  async setWorkspaceMode(
    workspaceId: string,
    mode: WorkspaceMode
  ): Promise<WorkspaceSummary | null> {
    if (isMocksEnabled()) return null;
    try {
      const response = await fetch(
        `${API_BASE_URL}/api/workspace/${encodeURIComponent(workspaceId)}/mode`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ mode }),
        }
      );
      if (!response.ok) return null;
      return (await response.json()) as WorkspaceSummary;
    } catch {
      return null;
    }
  },

  /**
   * List persisted workspaces from SQLite (falls back to default presets offline).
   */
  async listWorkspaces(): Promise<WorkspaceSummary[]> {
    const defaults: WorkspaceSummary[] = [
      {
        id: "ws-alex-stem",
        name: "Alex — ML Backpropagation & Gradient Descent",
        mode: "stem",
        created_at: "",
      },
      {
        id: "ws-alex-ielts",
        name: "Alex — IELTS Academic Writing Task 2",
        mode: "ielts",
        created_at: "",
      },
    ];
    if (isMocksEnabled()) return defaults;
    try {
      const response = await fetch(`${API_BASE_URL}/api/workspace/list`, {
        method: "GET",
        cache: "no-store",
      });
      if (!response.ok) return defaults;
      const items = (await response.json()) as WorkspaceSummary[];
      return items.length > 0 ? items : defaults;
    } catch {
      return defaults;
    }
  },
};
