"use client";

import React, { createContext, useCallback, useContext, useState } from "react";
import {
  SampleWorkspaceResponse,
  WorkspaceMode,
  isMocksEnabled,
  vyomApi,
} from "../lib/api";
import { DEMO_STUDENT_NAME } from "../lib/brand";

const DEFAULT_WORKSPACES: Record<WorkspaceMode, string> = {
  stem: "ws-alex-stem",
  ielts: "ws-alex-ielts",
};

export interface WorkspaceContextValue {
  studentName: string;
  workspaceId: string;
  mode: WorkspaceMode;
  isSampleLoaded: boolean;
  isLoadingSample: boolean;
  usingMocks: boolean;
  lastError: string | null;
  setWorkspaceId: (id: string) => void;
  setMode: (mode: WorkspaceMode) => void;
  toggleMode: () => void;
  loadSampleWorkspace: (overrideMode?: WorkspaceMode) => Promise<SampleWorkspaceResponse>;
}

const WorkspaceContext = createContext<WorkspaceContextValue | undefined>(
  undefined
);

export function WorkspaceProvider({
  children,
  initialMode = "stem",
}: {
  children: React.ReactNode;
  initialMode?: WorkspaceMode;
}) {
  const [mode, setModeState] = useState<WorkspaceMode>(initialMode);
  const [workspaceId, setWorkspaceId] = useState<string>(
    DEFAULT_WORKSPACES[initialMode]
  );
  const [workspaceMap, setWorkspaceMap] =
    useState<Record<WorkspaceMode, string>>(DEFAULT_WORKSPACES);
  const [isSampleLoaded, setIsSampleLoaded] = useState<boolean>(false);
  const [isLoadingSample, setIsLoadingSample] = useState<boolean>(false);
  const [usingMocks, setUsingMocks] = useState<boolean>(isMocksEnabled());
  const [lastError, setLastError] = useState<string | null>(null);

  const setMode = useCallback(
    (nextMode: WorkspaceMode) => {
      setModeState(nextMode);
      setWorkspaceId(workspaceMap[nextMode]);
    },
    [workspaceMap]
  );

  const toggleMode = useCallback(() => {
    setMode(mode === "stem" ? "ielts" : "stem");
  }, [mode, setMode]);

  const loadSampleWorkspace = useCallback(
    async (overrideMode?: WorkspaceMode) => {
      const targetMode = overrideMode ?? mode;
      setIsLoadingSample(true);
      setLastError(null);
      try {
        const res = await vyomApi.loadSampleWorkspace(targetMode);
        setModeState(res.mode);
        setWorkspaceId(res.workspace_id);
        if (res.available_workspaces) {
          setWorkspaceMap(res.available_workspaces);
        }
        setIsSampleLoaded(true);
        setUsingMocks(Boolean(res.from_mock) || isMocksEnabled());
        return res;
      } catch (err) {
        const message =
          err instanceof Error ? err.message : "Failed to load sample workspace";
        setLastError(message);
        throw err;
      } finally {
        setIsLoadingSample(false);
      }
    },
    [mode]
  );

  return (
    <WorkspaceContext.Provider
      value={{
        studentName: DEMO_STUDENT_NAME,
        workspaceId,
        mode,
        isSampleLoaded,
        isLoadingSample,
        usingMocks,
        lastError,
        setWorkspaceId,
        setMode,
        toggleMode,
        loadSampleWorkspace,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

/**
 * Hook for teammates' components (Graph, OCR Auditor, Quiz Arena, Revision Radar)
 * to read Alex's active workspaceId and STEM/IELTS mode.
 */
export function useWorkspace(): WorkspaceContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error("useWorkspace must be used inside a <WorkspaceProvider>.");
  }
  return ctx;
}
