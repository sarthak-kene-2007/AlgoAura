"use client";

import React, { memo } from "react";
import { Handle, Position, type Node, type NodeProps } from "@xyflow/react";
import { AlertCircle, CheckCircle2, Clock3 } from "lucide-react";
import { cn } from "@/lib/utils";
import type { KnowledgeNodeData, MasteryStatus } from "@/types/vyom";

export type ConceptFlowNode = Node<KnowledgeNodeData, "conceptNode">;

const STATUS_STYLE: Record<
  MasteryStatus,
  {
    border: string;
    strip: string;
    badgeBg: string;
    badgeText: string;
    bar: string;
    label: string;
    dot: string;
    icon: React.ComponentType<{ className?: string }>;
  }
> = {
  gap: {
    border: "border-[#EF5350]/55 hover:border-[#EF5350]",
    strip: "bg-[#EF5350]",
    badgeBg: "bg-[#FEECEC]",
    badgeText: "text-[#C62828]",
    bar: "bg-[#EF5350]",
    label: "Knowledge Gap",
    dot: "bg-[#EF5350]",
    icon: AlertCircle,
  },
  developing: {
    border: "border-[#FFB74D]/75 hover:border-[#FFB74D]",
    strip: "bg-[#FFB74D]",
    badgeBg: "bg-[#FFF5E2]",
    badgeText: "text-[#A86200]",
    bar: "bg-[#FFB74D]",
    label: "Developing",
    dot: "bg-[#FFB74D]",
    icon: Clock3,
  },
  mastered: {
    border: "border-[#36B978]/55 hover:border-[#36B978]",
    strip: "bg-[#36B978]",
    badgeBg: "bg-[#E7FAF1]",
    badgeText: "text-[#1C7C4E]",
    bar: "bg-[#36B978]",
    label: "Mastered",
    dot: "bg-[#36B978]",
    icon: CheckCircle2,
  },
};

function ConceptNodeComponent({ data, selected }: NodeProps<ConceptFlowNode>) {
  const style = STATUS_STYLE[data.status];
  const StatusIcon = style.icon;
  const pct = Math.round(
    (data.mastery_score <= 1 ? data.mastery_score * 100 : data.mastery_score)
  );

  return (
    <div
      className={cn(
        "group relative w-[236px] overflow-hidden rounded-2xl border-2 bg-white transition-all duration-200 vyom-card-shadow cursor-pointer",
        style.border,
        selected &&
          "ring-4 ring-[#813DE0]/25 border-[#5527C8] scale-[1.02]"
      )}
    >
      {/* Top Status Accent Bar */}
      <div className={cn("h-1.5 w-full", style.strip)} />

      <Handle
        type="target"
        position={Position.Left}
        className="!h-3 !w-3 !border-2 !border-white !bg-[#5527C8]"
      />

      <div className="p-3.5">
        {/* Category & Status Pill */}
        <div className="flex items-center justify-between gap-2">
          <span className="truncate text-[10px] font-bold uppercase tracking-wider text-[#10152F]/50">
            {data.category ?? "Concept"}
          </span>
          <span
            className={cn(
              "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold",
              style.badgeBg,
              style.badgeText
            )}
          >
            <StatusIcon className="h-3 w-3" />
            {style.label}
          </span>
        </div>

        {/* Concept Title */}
        <h4 className="mt-2 text-sm font-bold leading-snug text-[#10152F] group-hover:text-[#5527C8] transition-colors">
          {data.label}
        </h4>

        {/* Mastery Score Bar */}
        <div className="mt-3">
          <div className="flex items-center justify-between text-[11px]">
            <span className="font-medium text-[#10152F]/60">Mastery</span>
            <span className="font-mono font-bold text-[#10152F]">{pct}%</span>
          </div>
          <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-[#F3EEFF]">
            <div
              className={cn("h-full rounded-full transition-all duration-500", style.bar)}
              style={{ width: `${Math.max(4, Math.min(100, pct))}%` }}
            />
          </div>
        </div>
      </div>

      <Handle
        type="source"
        position={Position.Right}
        className="!h-3 !w-3 !border-2 !border-white !bg-[#FF781F]"
      />
    </div>
  );
}

export const ConceptNode = memo(ConceptNodeComponent);
