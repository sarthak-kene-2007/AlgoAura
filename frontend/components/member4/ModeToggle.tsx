"use client";

import React from "react";
import { useWorkspace } from "../../context/WorkspaceContext";
import { WorkspaceMode } from "../../lib/api";

export interface ModeToggleProps {
  /** Optional callback notified whenever the user switches Academic/STEM vs IELTS Prep. */
  onModeChange?: (mode: WorkspaceMode) => void;
  showCriteriaHint?: boolean;
  className?: string;
}

const IELTS_CRITERIA = [
  "Coherence & Cohesion",
  "Lexical Resource",
  "Grammatical Range & Accuracy",
  "Task Response",
];

/**
 * Standalone STEM / IELTS preset toggle backed by WorkspaceContext (`useWorkspace`).
 */
export function ModeToggle({
  onModeChange,
  showCriteriaHint = true,
  className = "",
}: ModeToggleProps) {
  const { mode, setMode } = useWorkspace();

  function selectMode(next: WorkspaceMode) {
    if (next === mode) return;
    setMode(next);
    onModeChange?.(next);
  }

  return (
    <div className={`inline-flex flex-col gap-1.5 ${className}`}>
      <div
        role="group"
        aria-label="Vyom AI learning mode preset"
        className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-1 dark:border-slate-700 dark:bg-slate-800"
      >
        <button
          type="button"
          onClick={() => selectMode("stem")}
          aria-pressed={mode === "stem"}
          className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
            mode === "stem"
              ? "bg-white text-indigo-700 shadow-sm dark:bg-slate-900 dark:text-indigo-300"
              : "text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
          }`}
        >
          Academic / STEM
        </button>
        <button
          type="button"
          onClick={() => selectMode("ielts")}
          aria-pressed={mode === "ielts"}
          className={`rounded-md px-3 py-1.5 text-xs font-semibold transition ${
            mode === "ielts"
              ? "bg-white text-indigo-700 shadow-sm dark:bg-slate-900 dark:text-indigo-300"
              : "text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
          }`}
        >
          IELTS Prep
        </button>
      </div>

      {showCriteriaHint && mode === "ielts" ? (
        <p className="text-[11px] text-slate-500 dark:text-slate-400">
          Mapped criteria: {IELTS_CRITERIA.join(" · ")}
        </p>
      ) : null}
    </div>
  );
}
