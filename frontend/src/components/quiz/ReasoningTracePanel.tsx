"use client";

import React from "react";
import {
  Activity,
  AlertTriangle,
  BookOpenCheck,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  CornerUpLeft,
  GitBranch,
  PanelRightClose,
  PanelRightOpen,
  SlidersHorizontal,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import type { AgentReasoningEvent, AgentTraceEventType } from "@/types/vyom";

const EVENT_CONFIG: Record<
  AgentTraceEventType,
  {
    icon: React.ComponentType<{ className?: string }>;
    ring: string;
    iconBg: string;
    iconColor: string;
    accentBadge: "purple" | "blue" | "orange" | "verified" | "contradiction";
  }
> = {
  answer_evaluated: {
    icon: CheckCircle2,
    ring: "border-[#36B978]/40",
    iconBg: "bg-[#E7FAF1]",
    iconColor: "text-[#36B978]",
    accentBadge: "verified",
  },
  mistake_classified: {
    icon: AlertTriangle,
    ring: "border-[#FF781F]/40",
    iconBg: "bg-[#FFE3CC]",
    iconColor: "text-[#FF781F]",
    accentBadge: "orange",
  },
  missing_prerequisite_detected: {
    icon: GitBranch,
    ring: "border-[#EF5350]/40",
    iconBg: "bg-[#FEECEC]",
    iconColor: "text-[#EF5350]",
    accentBadge: "contradiction",
  },
  backtracking_initiated: {
    icon: CornerUpLeft,
    ring: "border-[#168BEA]/40",
    iconBg: "bg-[#168BEA]/12",
    iconColor: "text-[#168BEA]",
    accentBadge: "blue",
  },
  remediation_suggested: {
    icon: BookOpenCheck,
    ring: "border-[#813DE0]/40",
    iconBg: "bg-[#F3EEFF]",
    iconColor: "text-[#5527C8]",
    accentBadge: "purple",
  },
  difficulty_adjusted: {
    icon: SlidersHorizontal,
    ring: "border-[#5527C8]/40",
    iconBg: "bg-[#E7DCFF]",
    iconColor: "text-[#5527C8]",
    accentBadge: "purple",
  },
};

function TraceTimelineList({ events }: { events: AgentReasoningEvent[] }) {
  if (events.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-[#E7DCFF] bg-[#FFF9F3] p-6 text-center text-xs text-[#10152F]/60">
        Submit an answer or explanation to observe the Live Agent Reasoning Trace.
      </div>
    );
  }

  return (
    <div className="relative space-y-4 pl-2">
      {/* Vertical Timeline Spine */}
      <div
        aria-hidden="true"
        className="absolute top-3 bottom-3 left-[21px] w-0.5 bg-gradient-to-b from-[#5527C8]/35 via-[#168BEA]/35 to-[#FF781F]/35"
      />

      {events.map((event) => {
        const cfg = EVENT_CONFIG[event.event_type] ?? EVENT_CONFIG.answer_evaluated;
        const Icon = cfg.icon;

        return (
          <div key={event.id} className="relative flex items-start gap-3.5">
            {/* Step Icon Node */}
            <div
              className={cn(
                "relative z-10 flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border bg-white shadow-xs",
                cfg.ring,
                cfg.iconBg,
                cfg.iconColor
              )}
            >
              <Icon className="h-4 w-4" />
            </div>

            {/* Event Card */}
            <div className="min-w-0 flex-1 rounded-2xl border border-[#E7DCFF]/80 bg-[#FFF9F3]/80 p-3.5 transition-colors hover:bg-white">
              <div className="flex flex-wrap items-center justify-between gap-1.5">
                <span className="text-xs font-bold text-[#10152F]">
                  {event.step_number}. {event.title}
                </span>
                <span className="font-mono text-[10px] font-semibold text-[#10152F]/50">
                  {event.timestamp}
                </span>
              </div>

              <p className="mt-1 text-xs leading-relaxed text-[#10152F]/75">
                {event.detail}
              </p>

              {event.concept_label && (
                <div className="mt-2">
                  <Badge variant={cfg.accentBadge} className="text-[10px]">
                    {event.concept_label}
                  </Badge>
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}

interface ReasoningTracePanelProps {
  events: AgentReasoningEvent[];
  collapsed: boolean;
  onToggleCollapse: () => void;
}

export function ReasoningTracePanel({
  events,
  collapsed,
  onToggleCollapse,
}: ReasoningTracePanelProps) {
  return (
    <>
      {/* Mobile / Tablet Trigger + Slide-Over Drawer */}
      <div className="xl:hidden">
        <Sheet>
          <SheetTrigger asChild>
            <Button variant="soft" className="w-full justify-between">
              <span className="inline-flex items-center gap-2">
                <Activity className="h-4 w-4 text-[#5527C8]" />
                Live Agent Reasoning Trace ({events.length} events)
              </span>
              <ChevronRight className="h-4 w-4" />
            </Button>
          </SheetTrigger>
          <SheetContent side="right" className="overflow-y-auto p-0">
            <SheetHeader className="border-b border-[#E7DCFF] bg-white p-6">
              <div className="flex items-center gap-2">
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-[#5527C8] to-[#168BEA] text-white">
                  <Activity className="h-4 w-4" />
                </span>
                <SheetTitle>Live Agent Reasoning Trace</SheetTitle>
              </div>
              <SheetDescription>
                Real-time diagnostic timeline of agent evaluation, prerequisite
                backtracking, and remediation steps.
              </SheetDescription>
            </SheetHeader>
            <div className="p-5">
              <TraceTimelineList events={events} />
            </div>
          </SheetContent>
        </Sheet>
      </div>

      {/* Desktop Collapsible Side Panel */}
      <div className="hidden xl:block">
        {collapsed ? (
          <Card className="flex flex-col items-center gap-3 bg-white p-3">
            <Button
              variant="soft"
              size="icon"
              onClick={onToggleCollapse}
              aria-label="Expand reasoning trace panel"
              title="Expand Live Agent Reasoning Trace"
            >
              <PanelRightOpen className="h-4 w-4" />
            </Button>
            <span className="rounded-full bg-[#F3EEFF] px-2 py-0.5 font-mono text-xs font-bold text-[#5527C8]">
              {events.length}
            </span>
            <span
              className="text-[11px] font-bold uppercase tracking-widest text-[#10152F]/55 [writing-mode:vertical-rl] rotate-180 py-2"
            >
              Agent Trace
            </span>
          </Card>
        ) : (
          <Card className="bg-white overflow-hidden">
            <CardHeader className="border-b border-[#F3EEFF] bg-gradient-to-r from-[#F3EEFF]/80 via-white to-[#FFF3E8]/80 py-4">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-[#5527C8] to-[#168BEA] text-white shadow-sm">
                    <Activity className="h-4 w-4" />
                  </span>
                  <div>
                    <CardTitle className="text-sm font-extrabold">
                      Live Agent Reasoning Trace
                    </CardTitle>
                    <p className="text-[11px] text-[#10152F]/60">
                      {events.length} diagnostic events
                    </p>
                  </div>
                </div>

                <Button
                  variant="ghost"
                  size="icon"
                  onClick={onToggleCollapse}
                  aria-label="Collapse reasoning trace panel"
                  title="Collapse panel"
                >
                  <PanelRightClose className="h-4 w-4" />
                </Button>
              </div>
            </CardHeader>

            <CardContent className="max-h-[580px] overflow-y-auto p-5">
              <TraceTimelineList events={events} />
            </CardContent>

            <div className="border-t border-[#F3EEFF] bg-[#FFF9F3] px-5 py-3 flex items-center justify-between text-[11px] text-[#10152F]/60">
              <span className="inline-flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-[#36B978] animate-pulse" />
                Trace viewer synced
              </span>
              <button
                type="button"
                onClick={onToggleCollapse}
                className="inline-flex items-center gap-1 font-semibold text-[#5527C8] hover:underline cursor-pointer"
              >
                <ChevronLeft className="h-3 w-3" />
                Collapse
              </button>
            </div>
          </Card>
        )}
      </div>
    </>
  );
}
