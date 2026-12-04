"use client";

import React, { useState } from "react";
import { Database, Loader2 } from "lucide-react";
import { useWorkspace } from "@/context/WorkspaceContext";
import type { SampleWorkspaceResponse } from "@/lib/api";
import { APP_NAME } from "@/lib/brand";
import { cn } from "@/lib/utils";

export interface LoadSampleButtonProps {
  /** Optional callback fired after Alex's sample workspace is activated. */
  onLoaded?: (result: SampleWorkspaceResponse) => void;
  compact?: boolean;
  className?: string;
}

/**
 * 1-click "Load Sample Workspace" safety-net button for Vyom AI header controls.
 * Seeds SQLite via POST /api/workspace/sample/load (or activates mocks if offline).
 */
export function LoadSampleButton({
  onLoaded,
  compact = true,
  className = "",
}: LoadSampleButtonProps) {
  const {
    mode,
    studentName,
    isSampleLoaded,
    isLoadingSample,
    loadSampleWorkspace,
  } = useWorkspace();
  const [notice, setNotice] = useState<string | null>(null);

  async function handleClick() {
    setNotice(null);
    const result = await loadSampleWorkspace(mode);
    setNotice(
      `${result.student} (${result.mode.toUpperCase()}) · ${result.concepts_count} nodes`
    );
    onLoaded?.(result);
  }

  return (
    <div className={cn("inline-flex items-center gap-2", className)}>
      <button
        type="button"
        onClick={handleClick}
        disabled={isLoadingSample}
        title={
          notice
            ? `${APP_NAME}: ${notice}`
            : `Seed & load ${studentName}'s ${mode.toUpperCase()} sample workspace`
        }
        aria-label={`Load ${studentName}'s sample workspace for ${APP_NAME}`}
        className={cn(
          "inline-flex items-center justify-center gap-1.5 rounded-xl font-bold text-white shadow-sm transition-all cursor-pointer disabled:cursor-not-allowed disabled:opacity-60",
          "vyom-cta-gradient hover:opacity-95",
          compact ? "px-3 py-1.5 text-xs" : "px-4 py-2 text-sm"
        )}
      >
        {isLoadingSample ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <Database className="h-3.5 w-3.5" />
        )}
        <span>
          {isLoadingSample
            ? "Loading..."
            : isSampleLoaded
              ? "Reload Sample"
              : "Load Sample Workspace"}
        </span>
      </button>
    </div>
  );
}
