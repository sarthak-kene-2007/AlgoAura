"use client";

import React, { useState } from "react";
import { useWorkspace } from "../../context/WorkspaceContext";
import { SampleWorkspaceResponse } from "../../lib/api";
import { APP_NAME } from "../../lib/brand";

export interface LoadSampleButtonProps {
  /** Optional callback fired after Alex's sample workspace is activated. */
  onLoaded?: (result: SampleWorkspaceResponse) => void;
  className?: string;
}

/**
 * Prominent 1-click "Load Sample Workspace" safety-net button for Vyom AI.
 * Seeds SQLite via POST /api/workspace/sample/load (or activates mocks if offline).
 */
export function LoadSampleButton({
  onLoaded,
  className = "",
}: LoadSampleButtonProps) {
  const {
    mode,
    studentName,
    workspaceId,
    isSampleLoaded,
    isLoadingSample,
    usingMocks,
    loadSampleWorkspace,
  } = useWorkspace();
  const [statusMessage, setStatusMessage] = useState<string | null>(null);

  async function handleClick() {
    setStatusMessage(null);
    const result = await loadSampleWorkspace(mode);
    const sourceLabel = result.from_mock ? "mock fallback" : "SQLite backend";
    setStatusMessage(
      `${APP_NAME}: Loaded ${result.student}'s ${result.mode.toUpperCase()} workspace (${result.concepts_count} concepts via ${sourceLabel}).`
    );
    onLoaded?.(result);
  }

  return (
    <div className={`inline-flex flex-col gap-1.5 ${className}`}>
      <button
        type="button"
        onClick={handleClick}
        disabled={isLoadingSample}
        aria-label={`Load ${studentName}'s sample workspace for ${APP_NAME}`}
        className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-400 focus:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60"
      >
        <svg
          className={`h-4 w-4 ${isLoadingSample ? "animate-spin" : ""}`}
          viewBox="0 0 24 24"
          fill="none"
          stroke="currentColor"
          strokeWidth={2}
          aria-hidden="true"
        >
          <path
            strokeLinecap="round"
            strokeLinejoin="round"
            d="M4 16v2a2 2 0 002 2h12a2 2 0 002-2v-2M7 10l5 5m0 0l5-5m-5 5V3"
          />
        </svg>
        <span>
          {isLoadingSample
            ? "Loading Sample..."
            : isSampleLoaded
              ? `Reload ${studentName}'s Sample`
              : "Load Sample Workspace"}
        </span>
      </button>

      {statusMessage ? (
        <p className="text-xs text-emerald-700 dark:text-emerald-400">
          {statusMessage}
        </p>
      ) : (
        <p className="text-xs text-slate-500 dark:text-slate-400">
          Active: <span className="font-mono">{workspaceId}</span>
          {usingMocks ? " (Mock mode)" : ""}
        </p>
      )}
    </div>
  );
}
