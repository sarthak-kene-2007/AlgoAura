"use client";

import React, { useState } from "react";
import { Check, FolderGit2, Plus } from "lucide-react";
import { useWorkspace } from "@/context/WorkspaceContext";
import { cn } from "@/lib/utils";

export interface WorkspaceSwitcherProps {
  className?: string;
}

/**
 * Header workspace ID switcher allowing quick switching between Alex's
 * STEM/IELTS sample workspaces, Member 3's demo workspace, or a custom ID.
 */
export function WorkspaceSwitcher({ className = "" }: WorkspaceSwitcherProps) {
  const { workspaceId, availableWorkspaces, switchWorkspace } = useWorkspace();
  const [editingCustom, setEditingCustom] = useState(false);
  const [customInput, setCustomInput] = useState("");

  function handleCustomSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = customInput.trim();
    if (!trimmed) return;
    switchWorkspace(trimmed);
    setCustomInput("");
    setEditingCustom(false);
  }

  return (
    <div className={cn("inline-flex items-center gap-1.5", className)}>
      <div className="inline-flex items-center gap-1.5 rounded-2xl border border-[#E7DCFF] bg-white px-2.5 py-1 shadow-xs">
        <FolderGit2 className="h-3.5 w-3.5 shrink-0 text-[#5527C8]" />
        {editingCustom ? (
          <form
            onSubmit={handleCustomSubmit}
            className="inline-flex items-center gap-1"
          >
            <input
              type="text"
              value={customInput}
              onChange={(e) => setCustomInput(e.target.value)}
              placeholder="workspace-id"
              aria-label="Enter custom workspace ID"
              className="w-28 rounded-lg border border-[#E7DCFF] px-1.5 py-0.5 text-xs font-mono text-[#10152F] focus:border-[#5527C8] focus:outline-none"
              autoFocus
            />
            <button
              type="submit"
              aria-label="Apply custom workspace ID"
              className="rounded-lg bg-[#5527C8] p-1 text-white hover:bg-[#441EA6] cursor-pointer"
            >
              <Check className="h-3 w-3" />
            </button>
          </form>
        ) : (
          <>
            <select
              aria-label="Active Vyom AI workspace"
              value={workspaceId}
              onChange={(e) => switchWorkspace(e.target.value)}
              className="max-w-[165px] truncate bg-transparent text-xs font-semibold text-[#10152F] focus:outline-none cursor-pointer"
            >
              {availableWorkspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.id} ({ws.mode.toUpperCase()})
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={() => setEditingCustom(true)}
              title="Switch to custom workspace ID"
              aria-label="Switch to custom workspace ID"
              className="rounded-lg p-0.5 text-[#10152F]/55 hover:bg-[#F3EEFF] hover:text-[#5527C8] cursor-pointer"
            >
              <Plus className="h-3.5 w-3.5" />
            </button>
          </>
        )}
      </div>
    </div>
  );
}
