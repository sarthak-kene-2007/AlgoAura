/**
 * Frontend TypeScript contracts for VYOM AI (Member 3).
 * Aligned with Member 2's `ocr_auditor/schemas.py` and the shared API contracts.
 */

export type AppTab = "vault" | "graph" | "quiz";

export type SourceType =
  | "textbook"
  | "slides"
  | "typed_notes"
  | "handwritten_notes";

export interface Citation {
  source_type: SourceType;
  filename: string;
  page: number;
  snippet: string;
}

export interface OCRResult {
  raw_text: string;
  cleaned_text: string;
  latex_expressions: string[];
  confidence_score: number;
  engine_used: "tesseract" | "vision_llm" | "hybrid" | "none";
  is_empty: boolean;
  warnings: string[];
}

export interface MissingConcept {
  concept: string;
  note_evidence: string;
  severity: "high" | "medium" | "low";
  explanation: string;
  textbook_citation?: Citation | null;
}

export interface Contradiction {
  concept: string;
  note_evidence: string;
  explanation: string;
  severity: "high" | "medium" | "low";
  textbook_citation?: Citation | null;
}

export interface PartiallyCoveredConcept {
  concept: string;
  note_evidence: string;
  missing_details: string;
  explanation: string;
  textbook_citation?: Citation | null;
}

export interface VerifiedConcept {
  concept: string;
  note_evidence: string;
  explanation: string;
  textbook_citation?: Citation | null;
}

export interface NoteAuditReport {
  workspace_id: string;
  missing_concepts: MissingConcept[];
  contradictions: Contradiction[];
  partially_covered_concepts: PartiallyCoveredConcept[];
  verified_concepts?: VerifiedConcept[];
  summary: string;
  warnings: string[];
}

export interface WorkspaceUploadResponse {
  workspace_id: string;
  filename: string;
  source_type: SourceType;
  extracted_preview: string;
  chunk_count: number;
  audit_report?: NoteAuditReport | null;
  ocr_result?: OCRResult | null;
  warnings: string[];
}

/** Frontend display item for the Vault Split-Screen OCR Viewer */
export interface VaultNoteDocument {
  id: string;
  filename: string;
  title: string;
  source_type: SourceType;
  page: number;
  total_pages: number;
  image_url: string;
  uploaded_at: string;
  ocr_result: OCRResult;
  extracted_text: string;
  audit_report: NoteAuditReport;
  source_references: Citation[];
}

/** Knowledge Graph types (React Flow + Backend GET /api/workspace/{id}/graph) */
export type MasteryStatus = "gap" | "developing" | "mastered";

export interface KnowledgeNodeData extends Record<string, unknown> {
  concept_id: string;
  label: string;
  status: MasteryStatus;
  mastery_score: number; // 0.0 to 1.0
  category?: string;
  prerequisite_ids: string[];
  prerequisite_labels?: string[];
  source_references: Citation[];
  learning_summary: string;
  last_reviewed_at?: string | null;
}

export interface KnowledgeGraphEdgeData {
  id: string;
  source: string;
  target: string;
  label?: string;
}

export interface KnowledgeGraphResponse {
  workspace_id: string;
  nodes: Array<{
    id: string;
    label: string;
    status: MasteryStatus;
    mastery_score: number;
    category?: string;
    prerequisite_ids: string[];
    source_references: Citation[];
    learning_summary: string;
    last_reviewed_at?: string | null;
    position?: { x: number; y: number };
  }>;
  edges: KnowledgeGraphEdgeData[];
}

/** Adaptive Quiz Arena types */
export type QuizMode = "mcq" | "feynman";
export type QuizDifficulty = "Easy" | "Medium" | "Hard";

export interface QuizOption {
  id: string;
  label: string;
  text: string;
}

export interface QuizQuestion {
  question_id: string;
  mode: QuizMode;
  concept_id: string;
  concept_name: string;
  difficulty: QuizDifficulty;
  prompt: string;
  hint?: string;
  options?: QuizOption[];
  source_reference?: Citation | null;
}

export type AgentTraceEventType =
  | "answer_evaluated"
  | "mistake_classified"
  | "missing_prerequisite_detected"
  | "backtracking_initiated"
  | "remediation_suggested"
  | "difficulty_adjusted";

export interface AgentReasoningEvent {
  id: string;
  step_number: number;
  event_type: AgentTraceEventType;
  title: string;
  detail: string;
  status: "completed" | "warning" | "info" | "success";
  timestamp: string;
  concept_label?: string;
  metadata?: Record<string, string | number>;
}

export interface QuizSubmissionResponse {
  question_id: string;
  is_correct: boolean;
  score: number; // 0 to 100
  feedback: string;
  explanation: string;
  next_difficulty?: QuizDifficulty;
  updated_mastery_score?: number;
  citation?: Citation | null;
  feynman_strengths?: string[];
  feynman_gaps?: string[];
  reasoning_trace: AgentReasoningEvent[];
}

/** Frontend Auth Session types (awaiting backend /api/auth/* wiring) */
export interface VyomUserSession {
  user_id: string;
  name: string;
  email: string;
  token?: string;
  is_demo_session: boolean;
}

export interface AuthResponse {
  user: VyomUserSession;
  access_token?: string;
}

