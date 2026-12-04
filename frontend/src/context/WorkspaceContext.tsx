"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import {
  SampleWorkspaceResponse,
  WorkspaceMode,
  WorkspaceSummary,
  isMocksEnabled,
  vyomApi,
} from "@/lib/api";
import { DEMO_STUDENT_NAME } from "@/lib/brand";

const WORKSPACE_STORAGE_KEY = "vyom_ai_active_workspace";

const DEFAULT_WORKSPACES: Record<WorkspaceMode, string> = {
  stem: "ws-alex-stem",
  ielts: "ws-alex-ielts",
};

const FALLBACK_WORKSPACE_LIST: WorkspaceSummary[] = [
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
  {
    id: "demo-calculus-ml-01",
    name: "Demo — Calculus & ML Chain",
    mode: "stem",
    created_at: "",
  },
];

export interface WorkspaceContextValue {
  studentName: string;
  workspaceId: string;
  mode: WorkspaceMode;
  availableWorkspaces: WorkspaceSummary[];
  isSampleLoaded: boolean;
  isLoadingSample: boolean;
  usingMocks: boolean;
  refreshToken: number;
  lastError: string | null;
  setWorkspaceId: (id: string) => void;
  switchWorkspace: (id: string, overrideMode?: WorkspaceMode) => void;
  setMode: (mode: WorkspaceMode) => void;
  toggleMode: () => void;
  triggerRefresh: () => void;
  loadSampleWorkspace: (
    overrideMode?: WorkspaceMode
  ) => Promise<SampleWorkspaceResponse>;
}

const WorkspaceContext = createContext<WorkspaceContextValue | undefined>(
  undefined
);

function persistWorkspaceSelection(workspaceId: string, mode: WorkspaceMode) {
  if (typeof window === "undefined") return;
  try {
    window.localStorage.setItem(
      WORKSPACE_STORAGE_KEY,
      JSON.stringify({ workspaceId, mode })
    );
  } catch {
    // Ignore storage errors in private browsing
  }
}

export function WorkspaceProvider({
  children,
  initialMode = "stem",
}: {
  children: React.ReactNode;
  initialMode?: WorkspaceMode;
}) {
  const [mode, setModeState] = useState<WorkspaceMode>(initialMode);
  const [workspaceId, setWorkspaceIdState] = useState<string>(
    DEFAULT_WORKSPACES[initialMode]
  );
  const [workspaceMap, setWorkspaceMap] =
    useState<Record<WorkspaceMode, string>>(DEFAULT_WORKSPACES);
  const [availableWorkspaces, setAvailableWorkspaces] = useState<
    WorkspaceSummary[]
  >(FALLBACK_WORKSPACE_LIST);
  const [isSampleLoaded, setIsSampleLoaded] = useState<boolean>(false);
  const [isLoadingSample, setIsLoadingSample] = useState<boolean>(false);
  const [usingMocks, setUsingMocks] = useState<boolean>(isMocksEnabled());
  const [refreshToken, setRefreshToken] = useState<number>(0);
  const [lastError, setLastError] = useState<string | null>(null);

  // Restore last active workspace & mode across page reloads
  useEffect(() => {
    if (typeof window === "undefined") return;
    let active = true;

    Promise.resolve().then(() => {
      if (!active) return;
      try {
        const raw = window.localStorage.getItem(WORKSPACE_STORAGE_KEY);
        if (raw) {
          const parsed = JSON.parse(raw) as {
            workspaceId?: string;
            mode?: WorkspaceMode;
          };
          if (parsed.mode === "stem" || parsed.mode === "ielts") {
            setModeState(parsed.mode);
          }
          if (parsed.workspaceId && parsed.workspaceId.trim()) {
            setWorkspaceIdState(parsed.workspaceId.trim());
          }
        }
      } catch {
        // Ignore invalid localStorage payload
      }
    });

    vyomApi.listWorkspaces().then((items) => {
      if (!active) return;
      if (items.length > 0) {
        setAvailableWorkspaces((prev) => {
          const seen = new Set(items.map((w) => w.id));
          const merged = [...items];
          for (const p of prev) {
            if (!seen.has(p.id)) merged.push(p);
          }
          return merged;
        });
      }
    });

    return () => {
      active = false;
    };
  }, []);

  const triggerRefresh = useCallback(() => {
    setRefreshToken((n) => n + 1);
  }, []);

  const setWorkspaceId = useCallback(
    (id: string) => {
      const cleanId = id.trim() || DEFAULT_WORKSPACES[mode];
      setWorkspaceIdState(cleanId);
      persistWorkspaceSelection(cleanId, mode);
      setRefreshToken((n) => n + 1);
    },
    [mode]
  );

  const switchWorkspace = useCallback(
    (id: string, overrideMode?: WorkspaceMode) => {
      const cleanId = id.trim();
      if (!cleanId) return;
      const matched = availableWorkspaces.find((w) => w.id === cleanId);
      const nextMode: WorkspaceMode =
        overrideMode ??
        matched?.mode ??
        (cleanId.toLowerCase().includes("ielts") ? "ielts" : mode);

      setModeState(nextMode);
      setWorkspaceIdState(cleanId);
      setAvailableWorkspaces((prev) =>
        prev.some((w) => w.id === cleanId)
          ? prev
          : [
              ...prev,
              {
                id: cleanId,
                name: `Workspace ${cleanId}`,
                mode: nextMode,
                created_at: "",
              },
            ]
      );
      persistWorkspaceSelection(cleanId, nextMode);
      setRefreshToken((n) => n + 1);
    },
    [availableWorkspaces, mode]
  );

  const setMode = useCallback(
    (nextMode: WorkspaceMode) => {
      const nextWorkspaceId = workspaceMap[nextMode];
      setModeState(nextMode);
      setWorkspaceIdState(nextWorkspaceId);
      persistWorkspaceSelection(nextWorkspaceId, nextMode);
      void vyomApi.setWorkspaceMode(nextWorkspaceId, nextMode);
      setRefreshToken((n) => n + 1);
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
        setWorkspaceIdState(res.workspace_id);
        if (res.available_workspaces) {
          setWorkspaceMap(res.available_workspaces);
        }
        setIsSampleLoaded(true);
        setUsingMocks(Boolean(res.from_mock) || isMocksEnabled());
        persistWorkspaceSelection(res.workspace_id, res.mode);
        setRefreshToken((n) => n + 1);
        return res;
      } catch (err) {
        const message =
          err instanceof Error
            ? err.message
            : "Failed to load sample workspace";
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
        availableWorkspaces,
        isSampleLoaded,
        isLoadingSample,
        usingMocks,
        refreshToken,
        lastError,
        setWorkspaceId,
        switchWorkspace,
        setMode,
        toggleMode,
        triggerRefresh,
        loadSampleWorkspace,
      }}
    >
      {children}
    </WorkspaceContext.Provider>
  );
}

/**
 * Hook for AppShell, page.tsx, Graph, OCR Vault, and Quiz Arena
 * to read/switch active workspaceId and STEM/IELTS preset mode.
 */
export function useWorkspace(): WorkspaceContextValue {
  const ctx = useContext(WorkspaceContext);
  if (!ctx) {
    throw new Error("useWorkspace must be used inside a <WorkspaceProvider>.");
  }
  return ctx;
}
