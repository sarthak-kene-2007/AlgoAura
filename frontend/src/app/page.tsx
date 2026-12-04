"use client";

import React, { useCallback, useEffect, useState } from "react";
import { KnowledgeGraphView } from "@/components/graph/KnowledgeGraphView";
import { QuizArenaView } from "@/components/quiz/QuizArenaView";
import { AppShell } from "@/components/shell/AppShell";
import { VaultSplitViewer } from "@/components/vault/VaultSplitViewer";
import { fetchWorkspaceGraph } from "@/lib/workspaceClient";
import {
  MOCK_INITIAL_TRACE,
  MOCK_VAULT_NOTES,
  MOCK_WORKSPACE_ID,
} from "@/mocks/vyomMockData";
import type {
  AppTab,
  KnowledgeGraphResponse,
  VaultNoteDocument,
} from "@/types/vyom";

export default function VyomWorkspacePage() {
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

  const loadGraph = useCallback(async () => {
    setGraphLoading(true);
    setGraphError(null);
    try {
      const res = await fetchWorkspaceGraph(MOCK_WORKSPACE_ID);
      setGraphData(res.data);
      setIsMockMode(res.isMockFallback);
    } catch {
      setGraphError("Unable to load knowledge graph.");
    } finally {
      setGraphLoading(false);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchWorkspaceGraph(MOCK_WORKSPACE_ID)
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
  }, []);

  const handleNoteAdded = (
    note: VaultNoteDocument,
    mockFallback: boolean
  ) => {
    setVaultNotes((prev) => [note, ...prev]);
    setIsMockMode(mockFallback);
  };

  const handlePracticeConcept = (conceptId: string) => {
    setQuizFocusConceptId(conceptId);
    setActiveTab("quiz");
  };

  return (
    <AppShell
      activeTab={activeTab}
      onTabChange={setActiveTab}
      isMockMode={isMockMode}
    >
      {activeTab === "vault" && (
        <VaultSplitViewer
          workspaceId={MOCK_WORKSPACE_ID}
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
          workspaceId={MOCK_WORKSPACE_ID}
          initialConceptId={quizFocusConceptId}
          initialTrace={MOCK_INITIAL_TRACE}
          onMockStatusChange={setIsMockMode}
        />
      )}
    </AppShell>
  );
}
