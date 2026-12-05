import {
  MOCK_FEYNMAN_QUESTIONS,
  MOCK_KNOWLEDGE_GRAPH,
  MOCK_MCQ_QUESTIONS,
  MOCK_VAULT_NOTES,
  MOCK_WORKSPACE_ID,
  buildMockSubmissionResponse,
} from "@/mocks/vyomMockData";
import type {
  AuthResponse,
  KnowledgeGraphResponse,
  QuizMode,
  QuizQuestion,
  QuizSubmissionResponse,
  SourceType,
  VaultNoteDocument,
  VyomUserSession,
  WorkspaceUploadResponse,
} from "@/types/vyom";

/**
 * Frontend-only HTTP adapter for Member 3 UI components.
 * Note: Member 4 owns `lib/api.ts`. Once Member 4's shared client and Member 1/2
 * FastAPI endpoints are wired up, responses from `/api/workspace/{id}/*` will be
 * consumed automatically without changing UI components.
 */

const API_BASE = (
  process.env.NEXT_PUBLIC_API_URL ||
  process.env.NEXT_PUBLIC_API_BASE_URL ||
  "http://localhost:8000"
).replace(/\/$/, "");

function shouldUseMocks(): boolean {
  return process.env.NEXT_PUBLIC_USE_MOCKS === "true";
}

export interface FetchResult<T> {
  data: T;
  isMockFallback: boolean;
  notice?: string;
}

function apiUrl(path: string): string {
  return `${API_BASE}${path}`;
}

export async function fetchWorkspaceGraph(
  workspaceId: string = MOCK_WORKSPACE_ID
): Promise<FetchResult<KnowledgeGraphResponse>> {
  if (shouldUseMocks()) {
    return {
      data: MOCK_KNOWLEDGE_GRAPH,
      isMockFallback: true,
      notice: "Mock mode enabled — showing frontend mock graph.",
    };
  }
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

  if (!shouldUseMocks()) {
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
      // Fall through to graceful local preview below when backend is offline
    }
  }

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

export async function fetchNextQuizQuestion(
  workspaceId: string = MOCK_WORKSPACE_ID,
  mode: QuizMode,
  conceptId?: string,
  indexHint = 0
): Promise<FetchResult<QuizQuestion>> {
  if (!shouldUseMocks()) {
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
      // Fall through to isolated mock question when backend is offline
    }
  }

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

export async function submitQuizAnswer(
  workspaceId: string = MOCK_WORKSPACE_ID,
  question: QuizQuestion,
  answer: string
): Promise<FetchResult<QuizSubmissionResponse>> {
  if (!shouldUseMocks()) {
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
            difficulty: question.difficulty,
            question_prompt: question.prompt,
            options: question.options ?? [],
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
      // Fall through to mock diagnostic response when backend is offline
    }
  }

  return {
    data: buildMockSubmissionResponse(question, answer),
    isMockFallback: true,
    notice:
      "Backend /quiz/submit unavailable — showing mock diagnostic feedback & trace.",
  };
}

const SESSION_STORAGE_KEY = "vyom_ai_session";
const sessionListeners = new Set<() => void>();
let cachedRawSession: string | null = null;
let cachedParsedSession: VyomUserSession | null = null;

function notifySessionListeners() {
  sessionListeners.forEach((listener) => listener());
}

export function subscribeUserSession(listener: () => void): () => void {
  sessionListeners.add(listener);
  if (typeof window !== "undefined") {
    const onStorage = (e: StorageEvent) => {
      if (e.key === SESSION_STORAGE_KEY) listener();
    };
    window.addEventListener("storage", onStorage);
    return () => {
      sessionListeners.delete(listener);
      window.removeEventListener("storage", onStorage);
    };
  }
  return () => {
    sessionListeners.delete(listener);
  };
}

export function getStoredUserSession(): VyomUserSession | null {
  if (typeof window === "undefined") return null;
  try {
    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY);
    if (raw === cachedRawSession) {
      return cachedParsedSession;
    }
    cachedRawSession = raw;
    if (!raw) {
      cachedParsedSession = null;
      return null;
    }
    const parsed = JSON.parse(raw) as VyomUserSession;
    cachedParsedSession = parsed?.email ? parsed : null;
    return cachedParsedSession;
  } catch {
    cachedParsedSession = null;
    return null;
  }
}

export function saveUserSession(session: VyomUserSession): void {
  if (typeof window === "undefined") return;
  const serialized = JSON.stringify(session);
  cachedRawSession = serialized;
  cachedParsedSession = session;
  window.localStorage.setItem(SESSION_STORAGE_KEY, serialized);
  notifySessionListeners();
}

export function clearUserSession(): void {
  if (typeof window === "undefined") return;
  cachedRawSession = null;
  cachedParsedSession = null;
  window.localStorage.removeItem(SESSION_STORAGE_KEY);
  notifySessionListeners();
}

/**
 * Attempts POST /api/auth/login or /api/auth/register; falls back to an isolated
 * frontend demo session when backend auth endpoints are not yet connected.
 */
export async function authenticateUser(params: {
  mode: "login" | "signup";
  email: string;
  password: string;
  name?: string;
}): Promise<FetchResult<VyomUserSession>> {
  const endpoint =
    params.mode === "signup" ? "/api/auth/register" : "/api/auth/login";

  if (!shouldUseMocks()) {
    let res: Response;
    try {
      res = await fetch(apiUrl(endpoint), {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          email: params.email,
          password: params.password,
          name: params.name,
        }),
      });
    } catch {
      res = undefined as unknown as Response;
    }

    if (res) {
      if (!res.ok) {
        let message = `Authentication failed (HTTP ${res.status}).`;
        try {
          const errBody = (await res.json()) as { detail?: string };
          if (typeof errBody?.detail === "string" && errBody.detail.trim()) {
            message = errBody.detail;
          }
        } catch {
          // Ignore non-JSON error body
        }
        throw new Error(message);
      }

      const payload = (await res.json()) as AuthResponse;
      const session: VyomUserSession = {
        ...payload.user,
        token: payload.access_token ?? payload.user?.token,
        is_demo_session: false,
      };
      saveUserSession(session);
      return { data: session, isMockFallback: false };
    }
  }

  const fallbackName =
    params.name?.trim() ||
    params.email.split("@")[0]?.replace(/[._-]+/g, " ") ||
    "Student";
  const formattedName = fallbackName
    .split(" ")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");

  const demoSession: VyomUserSession = {
    user_id: `demo-${Date.now()}`,
    name: formattedName,
    email: params.email.trim() || "student@vyom.ai",
    is_demo_session: true,
  };
  saveUserSession(demoSession);
  return {
    data: demoSession,
    isMockFallback: true,
    notice:
      "Backend /api/auth/* unavailable — signed in with frontend Demo Session.",
  };
}

