"use client";

import React from "react";
import { useWorkspace } from "@/context/WorkspaceContext";
import type { WorkspaceMode } from "@/lib/api";
import { cn } from "@/lib/utils";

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
 * STEM / IELTS preset toggle backed by WorkspaceContext (`useWorkspace`).
 */
export function ModeToggle({
  onModeChange,
  showCriteriaHint = false,
  className = "",
}: ModeToggleProps) {
  const { mode, setMode } = useWorkspace();

  function selectMode(next: WorkspaceMode) {
    if (next === mode) return;
    setMode(next);
    onModeChange?.(next);
  }

  return (
    <div className={cn("inline-flex flex-col gap-1", className)}>
      <div
        role="group"
        aria-label="Vyom AI learning mode preset"
        className="inline-flex items-center rounded-2xl border border-[#E7DCFF] bg-white p-1 shadow-xs"
      >
        <button
          type="button"
          onClick={() => selectMode("stem")}
          aria-pressed={mode === "stem"}
          className={cn(
            "rounded-xl px-2.5 py-1 text-xs font-bold transition-all cursor-pointer",
            mode === "stem"
              ? "bg-[#5527C8] text-white shadow-xs"
              : "text-[#10152F]/65 hover:bg-[#F3EEFF] hover:text-[#5527C8]"
          )}
        >
          Academic / STEM
        </button>
        <button
          type="button"
          onClick={() => selectMode("ielts")}
          aria-pressed={mode === "ielts"}
          className={cn(
            "rounded-xl px-2.5 py-1 text-xs font-bold transition-all cursor-pointer",
            mode === "ielts"
              ? "bg-[#FF781F] text-white shadow-xs"
              : "text-[#10152F]/65 hover:bg-[#FFF3E8] hover:text-[#C8530A]"
          )}
        >
          IELTS Prep
        </button>
      </div>

      {showCriteriaHint && mode === "ielts" ? (
        <p className="text-[11px] text-[#10152F]/65">
          Criteria: {IELTS_CRITERIA.join(" · ")}
        </p>
      ) : null}
    </div>
  );
}
