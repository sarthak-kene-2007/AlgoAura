"use client";

import React, { useCallback, useEffect, useMemo, useState } from "react";
import {
  Background,
  BackgroundVariant,
  Controls,
  MarkerType,
  MiniMap,
  Panel,
  ReactFlow,
  ReactFlowProvider,
  useEdgesState,
  useNodesState,
  useReactFlow,
  type Edge,
} from "@xyflow/react";
import {
  AlertCircle,
  ArrowRight,
  BookOpen,
  CheckCircle2,
  Clock3,
  GitFork,
  Info,
  Maximize2,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import {
  ConceptNode,
  type ConceptFlowNode,
} from "@/components/graph/ConceptNode";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import type {
  KnowledgeGraphResponse,
  KnowledgeNodeData,
  MasteryStatus,
} from "@/types/vyom";

const nodeTypes = {
  conceptNode: ConceptNode,
};

interface KnowledgeGraphViewProps {
  graphData: KnowledgeGraphResponse | null;
  loading: boolean;
  error: string | null;
  isMockMode: boolean;
  onRefresh: () => void;
  onPracticeConcept: (conceptId: string) => void;
}

/**
 * Computes a clean left-to-right topological DAG layout if backend nodes do not
 * already include explicit x/y coordinates.
 */
function buildFlowNodesAndEdges(graph: KnowledgeGraphResponse): {
  nodes: ConceptFlowNode[];
  edges: Edge[];
} {
  const labelById = new Map(graph.nodes.map((n) => [n.id, n.label]));

  // Compute topological depth for nodes without explicit positions
  const depthMap = new Map<string, number>();
  const nodeMap = new Map(graph.nodes.map((n) => [n.id, n]));

  const computeDepth = (id: string, visited = new Set<string>()): number => {
    if (depthMap.has(id)) return depthMap.get(id)!;
    if (visited.has(id)) return 0;
    visited.add(id);
    const node = nodeMap.get(id);
    if (!node || node.prerequisite_ids.length === 0) {
      depthMap.set(id, 0);
      return 0;
    }
    const maxParent = Math.max(
      ...node.prerequisite_ids.map((pid) => computeDepth(pid, visited))
    );
    const d = maxParent + 1;
    depthMap.set(id, d);
    return d;
  };

  graph.nodes.forEach((n) => computeDepth(n.id));

  const columnBuckets = new Map<number, string[]>();
  graph.nodes.forEach((n) => {
    const col = depthMap.get(n.id) ?? 0;
    const list = columnBuckets.get(col) ?? [];
    list.push(n.id);
    columnBuckets.set(col, list);
  });

  const nodes: ConceptFlowNode[] = graph.nodes.map((n) => {
    const col = depthMap.get(n.id) ?? 0;
    const bucket = columnBuckets.get(col) ?? [n.id];
    const rowIdx = bucket.indexOf(n.id);
    const fallbackPos = {
      x: 60 + col * 300,
      y: 70 + rowIdx * 175,
    };

    return {
      id: n.id,
      type: "conceptNode",
      position: n.position ?? fallbackPos,
      data: {
        concept_id: n.id,
        label: n.label,
        status: n.status,
        mastery_score: n.mastery_score,
        category: n.category,
        prerequisite_ids: n.prerequisite_ids,
        prerequisite_labels: n.prerequisite_ids.map(
          (pid) => labelById.get(pid) ?? pid
        ),
        source_references: n.source_references,
        learning_summary: n.learning_summary,
        last_reviewed_at: n.last_reviewed_at,
      },
    };
  });

  const edges: Edge[] = graph.edges.map((e) => {
    const targetStatus = nodeMap.get(e.target)?.status;
    const strokeColor =
      targetStatus === "gap"
        ? "#EF5350"
        : targetStatus === "developing"
        ? "#813DE0"
        : "#36B978";

    return {
      id: e.id,
      source: e.source,
      target: e.target,
      label: e.label,
      type: "smoothstep",
      animated: targetStatus === "gap",
      style: {
        stroke: strokeColor,
        strokeWidth: 2.2,
      },
      labelStyle: {
        fill: "#10152F",
        fontSize: 10,
        fontWeight: 700,
      },
      labelBgStyle: {
        fill: "#FFF9F3",
        fillOpacity: 0.92,
      },
      labelBgPadding: [6, 3] as [number, number],
      labelBgBorderRadius: 6,
      markerEnd: {
        type: MarkerType.ArrowClosed,
        color: strokeColor,
        width: 18,
        height: 18,
      },
    };
  });

  return { nodes, edges };
}

function GraphCanvasInner({
  graphData,
  loading,
  error,
  isMockMode,
  onRefresh,
  onPracticeConcept,
}: KnowledgeGraphViewProps) {
  const { fitView, setCenter } = useReactFlow();
  const [nodes, setNodes, onNodesChange] = useNodesState<ConceptFlowNode>([]);
  const [edges, setEdges, onEdgesChange] = useEdgesState<Edge>([]);
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState<MasteryStatus | "all">(
    "all"
  );

  useEffect(() => {
    if (!graphData) return;
    const built = buildFlowNodesAndEdges(graphData);
    setNodes(built.nodes);
    setEdges(built.edges);
    const timer = setTimeout(() => {
      fitView({ padding: 0.22, duration: 400 });
    }, 60);
    return () => clearTimeout(timer);
  }, [graphData, setNodes, setEdges, fitView]);

  const filteredNodes = useMemo(() => {
    if (statusFilter === "all") return nodes;
    return nodes.map((node) => ({
      ...node,
      style: {
        opacity: node.data.status === statusFilter ? 1 : 0.28,
        transition: "opacity 200ms ease",
      },
    }));
  }, [nodes, statusFilter]);

  const selectedNode = useMemo(
    () => nodes.find((n) => n.id === selectedNodeId) ?? null,
    [nodes, selectedNodeId]
  );

  const counts = useMemo(() => {
    const gap = nodes.filter((n) => n.data.status === "gap").length;
    const developing = nodes.filter((n) => n.data.status === "developing").length;
    const mastered = nodes.filter((n) => n.data.status === "mastered").length;
    return { gap, developing, mastered, total: nodes.length };
  }, [nodes]);

  const handleFocusNode = useCallback(
    (nodeId: string) => {
      const target = nodes.find((n) => n.id === nodeId);
      if (!target) return;
      setSelectedNodeId(nodeId);
      setCenter(target.position.x + 118, target.position.y + 60, {
        zoom: 1.05,
        duration: 450,
      });
    },
    [nodes, setCenter]
  );

  if (loading) {
    return (
      <Card className="flex h-[560px] flex-col items-center justify-center bg-white p-8">
        <div className="h-11 w-11 animate-spin rounded-full border-4 border-[#E7DCFF] border-t-[#5527C8]" />
        <p className="mt-4 text-sm font-semibold text-[#10152F]">
          Loading Prerequisite Knowledge Graph...
        </p>
      </Card>
    );
  }

  if (error && !graphData) {
    return (
      <Card className="flex h-[480px] flex-col items-center justify-center bg-white p-8 text-center">
        <AlertCircle className="h-10 w-10 text-[#EF5350]" />
        <h2 className="mt-3 text-base font-bold text-[#10152F]">
          Could Not Load Knowledge Graph
        </h2>
        <p className="mt-1 max-w-md text-sm text-[#10152F]/65">{error}</p>
        <Button variant="vyom" className="mt-4" onClick={onRefresh}>
          <RefreshCw className="h-4 w-4" />
          Retry
        </Button>
      </Card>
    );
  }

  if (!graphData || graphData.nodes.length === 0) {
    return (
      <Card className="flex h-[480px] flex-col items-center justify-center border-2 border-dashed border-[#E7DCFF] bg-white p-8 text-center">
        <GitFork className="h-10 w-10 text-[#5527C8]" />
        <h2 className="mt-3 text-base font-bold text-[#10152F]">
          No Concept Nodes Yet
        </h2>
        <p className="mt-1 max-w-md text-sm text-[#10152F]/65">
          Upload study materials or notes in the Vault to populate your
          prerequisite knowledge graph.
        </p>
      </Card>
    );
  }

  const selectedMasteryPct = selectedNode
    ? Math.round(
        selectedNode.data.mastery_score <= 1
          ? selectedNode.data.mastery_score * 100
          : selectedNode.data.mastery_score
      )
    : 0;

  return (
    <div className="space-y-4">
      {/* Legend & Quick Controls Bar */}
      <div className="flex flex-col gap-3 rounded-2xl border border-[#E7DCFF] bg-white p-4 vyom-soft-shadow lg:flex-row lg:items-center lg:justify-between">
        {/* Knowledge Status Legend */}
        <div className="flex flex-wrap items-center gap-2">
          <span className="mr-1 text-xs font-bold uppercase tracking-wider text-[#10152F]/50">
            Status Legend:
          </span>

          <button
            type="button"
            onClick={() =>
              setStatusFilter((s) => (s === "gap" ? "all" : "gap"))
            }
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold transition-all cursor-pointer",
              statusFilter === "gap"
                ? "border-[#EF5350] bg-[#EF5350] text-white"
                : "border-[#EF5350]/40 bg-[#FEECEC] text-[#C62828] hover:bg-[#FEECEC]/80"
            )}
          >
            <span
              className={cn(
                "h-2 w-2 rounded-full",
                statusFilter === "gap" ? "bg-white" : "bg-[#EF5350]"
              )}
            />
            RED: Knowledge Gap ({counts.gap})
          </button>

          <button
            type="button"
            onClick={() =>
              setStatusFilter((s) => (s === "developing" ? "all" : "developing"))
            }
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold transition-all cursor-pointer",
              statusFilter === "developing"
                ? "border-[#FFB74D] bg-[#FFB74D] text-[#10152F]"
                : "border-[#FFB74D]/55 bg-[#FFF5E2] text-[#A86200] hover:bg-[#FFF5E2]/80"
            )}
          >
            <span
              className={cn(
                "h-2 w-2 rounded-full",
                statusFilter === "developing" ? "bg-[#10152F]" : "bg-[#FFB74D]"
              )}
            />
            AMBER: Developing ({counts.developing})
          </button>

          <button
            type="button"
            onClick={() =>
              setStatusFilter((s) => (s === "mastered" ? "all" : "mastered"))
            }
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold transition-all cursor-pointer",
              statusFilter === "mastered"
                ? "border-[#36B978] bg-[#36B978] text-white"
                : "border-[#36B978]/40 bg-[#E7FAF1] text-[#1C7C4E] hover:bg-[#E7FAF1]/80"
            )}
          >
            <span
              className={cn(
                "h-2 w-2 rounded-full",
                statusFilter === "mastered" ? "bg-white" : "bg-[#36B978]"
              )}
            />
            GREEN: Mastered ({counts.mastered})
          </button>

          {statusFilter !== "all" && (
            <button
              type="button"
              onClick={() => setStatusFilter("all")}
              className="text-xs font-semibold text-[#5527C8] underline underline-offset-2 cursor-pointer"
            >
              Show All ({counts.total})
            </button>
          )}
        </div>

        {/* Canvas Actions */}
        <div className="flex flex-wrap items-center gap-2">
          {isMockMode && (
            <Badge variant="orange">
              <Info className="h-3 w-3" />
              Mock Graph
            </Badge>
          )}
          <Button
            variant="outline"
            size="sm"
            onClick={() => fitView({ padding: 0.22, duration: 400 })}
          >
            <Maximize2 className="h-3.5 w-3.5" />
            Fit to View
          </Button>
          <Button variant="soft" size="sm" onClick={onRefresh}>
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </Button>
        </div>
      </div>

      {/* React Flow Canvas Card */}
      <Card className="relative h-[540px] sm:h-[620px] w-full overflow-hidden bg-white">
        <ReactFlow
          nodes={filteredNodes}
          edges={edges}
          onNodesChange={onNodesChange}
          onEdgesChange={onEdgesChange}
          nodeTypes={nodeTypes}
          onNodeClick={(_evt, node) => setSelectedNodeId(node.id)}
          fitView
          fitViewOptions={{ padding: 0.22 }}
          minZoom={0.4}
          maxZoom={1.8}
          proOptions={{ hideAttribution: true }}
        >
          <Background
            variant={BackgroundVariant.Dots}
            gap={20}
            size={1.4}
            color="#DDD2FA"
          />
          <Controls showInteractive={false} />
          <MiniMap
            pannable
            zoomable
            className="hidden sm:block"
            nodeColor={(n) => {
              const st = (n.data as KnowledgeNodeData | undefined)?.status;
              if (st === "gap") return "#EF5350";
              if (st === "developing") return "#FFB74D";
              return "#36B978";
            }}
          />
          <Panel
            position="top-left"
            className="rounded-xl border border-[#E7DCFF] bg-white/95 px-3 py-2 text-xs font-medium text-[#10152F]/75 shadow-sm backdrop-blur-sm"
          >
            Click any concept node to inspect prerequisites, mastery score, and
            citations.
          </Panel>
        </ReactFlow>
      </Card>

      {/* Node Inspector Drawer */}
      <Sheet
        open={Boolean(selectedNode)}
        onOpenChange={(open) => {
          if (!open) setSelectedNodeId(null);
        }}
      >
        <SheetContent side="right" className="overflow-y-auto p-0">
          {selectedNode && (
            <div className="flex h-full flex-col">
              <SheetHeader className="border-b border-[#E7DCFF] bg-white p-6">
                <div className="flex flex-wrap items-center gap-2 pr-8">
                  <Badge variant="purple">
                    {selectedNode.data.category ?? "Concept"}
                  </Badge>
                  <Badge variant={selectedNode.data.status}>
                    {selectedNode.data.status === "gap" && (
                      <>
                        <AlertCircle className="h-3 w-3" />
                        Knowledge Gap
                      </>
                    )}
                    {selectedNode.data.status === "developing" && (
                      <>
                        <Clock3 className="h-3 w-3" />
                        Developing
                      </>
                    )}
                    {selectedNode.data.status === "mastered" && (
                      <>
                        <CheckCircle2 className="h-3 w-3" />
                        Mastered
                      </>
                    )}
                  </Badge>
                </div>
                <SheetTitle className="mt-2 text-xl font-extrabold text-[#10152F]">
                  {selectedNode.data.label}
                </SheetTitle>
                <SheetDescription>
                  Prerequisite mastery breakdown &amp; grounded reference
                  materials.
                </SheetDescription>
              </SheetHeader>

              <div className="flex-1 space-y-5 p-6">
                {/* Mastery Score Card */}
                <div className="rounded-2xl border border-[#E7DCFF] bg-white p-4 vyom-soft-shadow">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold uppercase tracking-wider text-[#10152F]/55">
                      Mastery Score
                    </span>
                    <span className="font-mono text-lg font-extrabold text-[#10152F]">
                      {selectedMasteryPct}%
                    </span>
                  </div>
                  <Progress
                    value={selectedMasteryPct}
                    className="mt-2.5 h-3"
                    indicatorClassName={
                      selectedNode.data.status === "gap"
                        ? "bg-none bg-[#EF5350]"
                        : selectedNode.data.status === "developing"
                        ? "bg-none bg-[#FFB74D]"
                        : "bg-none bg-[#36B978]"
                    }
                  />
                  {selectedNode.data.last_reviewed_at && (
                    <p className="mt-2 text-[11px] text-[#10152F]/55">
                      Last reviewed:{" "}
                      {new Date(
                        selectedNode.data.last_reviewed_at
                      ).toLocaleString()}
                    </p>
                  )}
                </div>

                {/* Learning Information */}
                <div className="rounded-2xl border border-[#E7DCFF] bg-gradient-to-br from-[#F3EEFF]/70 to-white p-4">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-[#5527C8]">
                    Concept Summary &amp; Diagnostics
                  </h4>
                  <p className="mt-2 text-sm leading-relaxed text-[#10152F]/85">
                    {selectedNode.data.learning_summary}
                  </p>
                </div>

                {/* Prerequisite Concepts */}
                <div className="rounded-2xl border border-[#E7DCFF] bg-white p-4">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-[#10152F]/55">
                    Related Prerequisite Concepts (
                    {selectedNode.data.prerequisite_ids.length})
                  </h4>
                  {selectedNode.data.prerequisite_ids.length === 0 ? (
                    <p className="mt-2 text-xs text-[#10152F]/60">
                      Foundational root concept — no upstream prerequisites.
                    </p>
                  ) : (
                    <div className="mt-2.5 flex flex-wrap gap-2">
                      {selectedNode.data.prerequisite_ids.map((pid, idx) => {
                        const label =
                          selectedNode.data.prerequisite_labels?.[idx] ?? pid;
                        return (
                          <button
                            key={pid}
                            type="button"
                            onClick={() => handleFocusNode(pid)}
                            className="inline-flex items-center gap-1.5 rounded-xl border border-[#E7DCFF] bg-[#F3EEFF]/70 px-3 py-1.5 text-xs font-semibold text-[#5527C8] hover:bg-[#E7DCFF] transition-colors cursor-pointer"
                          >
                            <span>{label}</span>
                            <ArrowRight className="h-3 w-3" />
                          </button>
                        );
                      })}
                    </div>
                  )}
                </div>

                {/* Source References */}
                <div className="rounded-2xl border border-[#E7DCFF] bg-white p-4">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-[#10152F]/55">
                    Source References (
                    {selectedNode.data.source_references.length})
                  </h4>
                  <div className="mt-2.5 space-y-2.5">
                    {selectedNode.data.source_references.map((ref, idx) => (
                      <div
                        key={idx}
                        className="rounded-xl border border-[#E7DCFF]/80 bg-[#FFF9F3] p-3 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2 font-bold text-[#10152F]">
                          <span className="inline-flex items-center gap-1.5 truncate">
                            <BookOpen className="h-3.5 w-3.5 text-[#5527C8]" />
                            {ref.filename}
                          </span>
                          <Badge variant="purple" className="shrink-0">
                            Page {ref.page}
                          </Badge>
                        </div>
                        <p className="mt-1.5 leading-relaxed text-[#10152F]/70">
                          &ldquo;{ref.snippet}&rdquo;
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>

              {/* Drawer Footer CTA */}
              <div className="border-t border-[#E7DCFF] bg-white p-5">
                <Button
                  variant="vyom"
                  className="w-full"
                  onClick={() => {
                    const cid = selectedNode.data.concept_id;
                    setSelectedNodeId(null);
                    onPracticeConcept(cid);
                  }}
                >
                  <Sparkles className="h-4 w-4" />
                  Practice &ldquo;{selectedNode.data.label}&rdquo; in Quiz Arena
                </Button>
              </div>
            </div>
          )}
        </SheetContent>
      </Sheet>
    </div>
  );
}

export function KnowledgeGraphView(props: KnowledgeGraphViewProps) {
  return (
    <ReactFlowProvider>
      <GraphCanvasInner {...props} />
    </ReactFlowProvider>
  );
}
