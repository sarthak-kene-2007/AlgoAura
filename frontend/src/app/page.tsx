"use client";

import React, { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { useRouter } from "next/navigation";
import { KnowledgeGraphView } from "@/components/graph/KnowledgeGraphView";
import { QuizArenaView } from "@/components/quiz/QuizArenaView";
import { AppShell } from "@/components/shell/AppShell";
import { VaultSplitViewer } from "@/components/vault/VaultSplitViewer";
import { useWorkspace } from "@/context/WorkspaceContext";
import { vyomApi } from "@/lib/api";
import {
  clearUserSession,
  fetchWorkspaceGraph,
  getStoredUserSession,
  subscribeUserSession,
} from "@/lib/workspaceClient";
import {
  MOCK_INITIAL_TRACE,
  MOCK_VAULT_NOTES,
  MOCK_WORKSPACE_ID,
} from "@/mocks/vyomMockData";
import type {
  AppTab,
  KnowledgeGraphResponse,
  VaultNoteDocument,
  VyomUserSession,
} from "@/types/vyom";

const SESSION_HYDRATING = Symbol("hydrating");

export default function VyomWorkspacePage() {
  const router = useRouter();
  const sessionState = useSyncExternalStore<
    VyomUserSession | null | typeof SESSION_HYDRATING
  >(
    subscribeUserSession,
    getStoredUserSession,
    () => SESSION_HYDRATING
  );

  const [activeTab, setActiveTab] = useState<AppTab>("vault");
  const [vaultNotes, setVaultNotes] =
    useState<VaultNoteDocument[]>(MOCK_VAULT_NOTES);

  const [graphData, setGraphData] = useState<KnowledgeGraphResponse | null>(
    null
  );
  const [graphLoading, setGraphLoading] = useState<boolean>(true);
  const [graphError, setGraphError] = useState<string | null>(null);

  const [quizFocusConceptId, setQuizFocusConceptId] = useState<
    string | undefined
  >(undefined);
  const [isMockMode, setIsMockMode] = useState<boolean>(true);
  const { workspaceId, mode, refreshToken } = useWorkspace();

  useEffect(() => {
    if (sessionState === null) {
      router.replace("/login");
    }
  }, [sessionState, router]);

  const loadGraph = useCallback(async () => {
    setGraphLoading(true);
    setGraphError(null);
    try {
      const res =
        workspaceId === MOCK_WORKSPACE_ID
          ? await fetchWorkspaceGraph(workspaceId)
          : await vyomApi.fetchGraphForApp(workspaceId, mode);
      setGraphData(res.data);
      setIsMockMode(res.isMockFallback);
    } catch {
      setGraphError("Unable to load knowledge graph.");
    } finally {
      setGraphLoading(false);
    }
  }, [workspaceId, mode]);

  useEffect(() => {
    if (!sessionState || sessionState === SESSION_HYDRATING) return;
    let active = true;
    const loader =
      workspaceId === MOCK_WORKSPACE_ID
        ? fetchWorkspaceGraph(workspaceId)
        : vyomApi.fetchGraphForApp(workspaceId, mode);
    loader
      .then((res) => {
        if (!active) return;
        setGraphData(res.data);
        setIsMockMode(res.isMockFallback);
      })
      .catch(() => {
        if (!active) return;
        setGraphError("Unable to load knowledge graph.");
      })
      .finally(() => {
        if (active) setGraphLoading(false);
      });
    return () => {
      active = false;
    };
  }, [sessionState, workspaceId, mode, refreshToken]);

  const handleNoteAdded = (
    note: VaultNoteDocument,
    mockFallback: boolean
  ) => {
    setVaultNotes((prev) => [note, ...prev]);
    setIsMockMode(mockFallback);
    if (!mockFallback) {
      void loadGraph();
    }
  };

  const handleTabChange = (tab: AppTab) => {
    setActiveTab(tab);
    if (tab === "graph") {
      void loadGraph();
    }
  };

  const handlePracticeConcept = (conceptId: string) => {
    setQuizFocusConceptId(conceptId);
    setActiveTab("quiz");
  };

  const handleSignOut = () => {
    clearUserSession();
    router.push("/login");
  };

  if (sessionState === SESSION_HYDRATING || sessionState === null) {
    return (
      <div className="flex min-h-screen flex-col items-center justify-center bg-[#FFF9F3] px-4">
        <div className="h-10 w-10 animate-spin rounded-full border-4 border-[#E7DCFF] border-t-[#5527C8]" />
        <p className="mt-4 text-sm font-semibold text-[#10152F]/75">
          {sessionState === null
            ? "Redirecting to VYOM AI sign in..."
            : "Loading VYOM AI workspace..."}
        </p>
      </div>
    );
  }

  return (
    <AppShell
      activeTab={activeTab}
      onTabChange={handleTabChange}
      isMockMode={isMockMode}
      userSession={sessionState}
      onSignOut={handleSignOut}
    >
      {activeTab === "vault" && (
        <VaultSplitViewer
          workspaceId={workspaceId}
          notes={vaultNotes}
          onNoteAdded={handleNoteAdded}
          isMockMode={isMockMode}
        />
      )}

      {activeTab === "graph" && (
        <KnowledgeGraphView
          graphData={graphData}
          loading={graphLoading}
          error={graphError}
          isMockMode={isMockMode}
          onRefresh={loadGraph}
          onPracticeConcept={handlePracticeConcept}
        />
      )}

      {activeTab === "quiz" && (
        <QuizArenaView
          key={workspaceId}
          workspaceId={workspaceId}
          initialConceptId={quizFocusConceptId}
          initialTrace={MOCK_INITIAL_TRACE}
          onMockStatusChange={setIsMockMode}
          onAnswerSubmitted={(mockFallback) => {
            if (!mockFallback) void loadGraph();
          }}
        />
      )}
    </AppShell>
  );
}
