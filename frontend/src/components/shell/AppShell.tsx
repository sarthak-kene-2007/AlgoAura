"use client";

import React, { useState } from "react";
import {
  FileScan,
  GitFork,
  LogOut,
  Menu,
  Sparkles,
  ChevronRight,
  Layers,
  UserCircle2,
} from "lucide-react";
import { VyomLogo } from "@/components/brand/VyomLogo";
import {
  LoadSampleButton,
  ModeToggle,
  WorkspaceSwitcher,
} from "@/components/member4";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetContent,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { cn } from "@/lib/utils";
import type { AppTab, VyomUserSession } from "@/types/vyom";

interface NavItem {
  id: AppTab;
  label: string;
  subtitle: string;
  icon: React.ComponentType<{ className?: string }>;
  accentDot: string;
}

const NAV_ITEMS: NavItem[] = [
  {
    id: "vault",
    label: "VAULT",
    subtitle: "Split-Screen OCR & Note Audit",
    icon: FileScan,
    accentDot: "bg-[#FF781F]",
  },
  {
    id: "graph",
    label: "GRAPH",
    subtitle: "Prerequisite Knowledge Graph",
    icon: GitFork,
    accentDot: "bg-[#168BEA]",
  },
  {
    id: "quiz",
    label: "QUIZ",
    subtitle: "Adaptive Arena & Feynman",
    icon: Sparkles,
    accentDot: "bg-[#36B978]",
  },
];

const TAB_META: Record<
  AppTab,
  { heading: string; description: string; badge: string }
> = {
  vault: {
    heading: "Handwritten Note Vault",
    description:
      "Compare original handwritten pages side-by-side against extracted OCR text, math expressions, and Note Auditor findings.",
    badge: "Split-Screen OCR Viewer",
  },
  graph: {
    heading: "Prerequisite Knowledge Graph",
    description:
      "Inspect concept dependencies, mastery health, and source textbook citations across your study workspace.",
    badge: "Interactive Concept DAG",
  },
  quiz: {
    heading: "Adaptive Quiz Arena",
    description:
      "Test recall with adaptive MCQs or Feynman voice/text explanations while watching the Live Agent Reasoning Trace.",
    badge: "Diagnostic & Feynman Mode",
  },
};

interface SidebarBodyProps {
  activeTab: AppTab;
  onSelectTab: (tab: AppTab) => void;
  isMockMode: boolean;
  userSession: VyomUserSession | null;
  onSignOut: () => void;
}

function SidebarBody({
  activeTab,
  onSelectTab,
  isMockMode,
  userSession,
  onSignOut,
}: SidebarBodyProps) {
  return (
    <div className="flex h-full flex-col justify-between p-5 text-white">
      <div>
        {/* Brand Header */}
        <div className="mb-8 px-1 pt-1">
          <VyomLogo variant="on-dark" size="md" showTagline />
        </div>

        {/* Section Label */}
        <div className="mb-3 flex items-center justify-between px-3">
          <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-white/45">
            Learning Workspace
          </span>
          <Layers className="h-3.5 w-3.5 text-[#FFD5B5]/60" />
        </div>

        {/* Primary Navigation */}
        <nav aria-label="Primary Workspace Navigation" className="space-y-2">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;

            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectTab(item.id)}
                className={cn(
                  "group relative flex w-full items-center gap-3.5 rounded-2xl px-3.5 py-3.5 text-left transition-all duration-200 cursor-pointer",
                  isActive
                    ? "bg-gradient-to-r from-[#FF781F]/95 via-[#813DE0]/95 to-[#5527C8] text-white shadow-lg shadow-[#5527C8]/35"
                    : "text-white/75 hover:bg-white/10 hover:text-white"
                )}
              >
                <div
                  className={cn(
                    "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl transition-colors",
                    isActive
                      ? "bg-white/20 text-white"
                      : "bg-white/8 text-[#FFD5B5] group-hover:bg-white/15"
                  )}
                >
                  <Icon className="h-5 w-5" />
                </div>

                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-bold tracking-wide">
                      {item.label}
                    </span>
                    <span
                      className={cn(
                        "h-1.5 w-1.5 rounded-full transition-transform",
                        isActive ? "bg-white scale-110" : item.accentDot
                      )}
                    />
                  </div>
                  <p
                    className={cn(
                      "truncate text-xs mt-0.5",
                      isActive ? "text-white/90" : "text-white/50"
                    )}
                  >
                    {item.subtitle}
                  </p>
                </div>

                <ChevronRight
                  className={cn(
                    "h-4 w-4 shrink-0 transition-transform duration-200",
                    isActive
                      ? "translate-x-0 text-white"
                      : "-translate-x-1 text-white/30 opacity-0 group-hover:translate-x-0 group-hover:opacity-100"
                  )}
                />
              </button>
            );
          })}
        </nav>
      </div>

      {/* Bottom Workspace & User Session Card */}
      <div className="mt-6 space-y-3">
        <div className="rounded-2xl border border-white/12 bg-white/6 p-4 backdrop-blur-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="text-xs font-semibold text-white/90">
              Adaptive Engine
            </span>
            <span
              className={cn(
                "inline-flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider",
                isMockMode
                  ? "bg-[#FFE3CC]/20 text-[#FFD5B5] border border-[#FF781F]/35"
                  : "bg-[#36B978]/20 text-[#B9F0DA] border border-[#36B978]/40"
              )}
            >
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  isMockMode ? "bg-[#FF781F]" : "bg-[#36B978]"
                )}
              />
              {isMockMode ? "Mock Data" : "API Live"}
            </span>
          </div>
          <p className="mt-2 text-xs leading-relaxed text-white/60">
            {isMockMode
              ? "Displaying isolated frontend mock data until backend services are connected."
              : "Connected to Vyom AI workspace endpoints."}
          </p>
        </div>

        {userSession && (
          <div className="flex items-center justify-between gap-2 rounded-2xl border border-white/12 bg-white/8 px-3.5 py-3">
            <div className="flex min-w-0 items-center gap-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#FF781F] to-[#813DE0] text-white">
                <UserCircle2 className="h-4.5 w-4.5" />
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-bold text-white">
                  {userSession.name}
                </p>
                <p className="truncate text-[10px] text-white/55">
                  {userSession.email}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onSignOut}
              title="Sign out"
              aria-label="Sign out"
              className="shrink-0 rounded-xl p-2 text-white/70 hover:bg-white/15 hover:text-[#FFD5B5] transition-colors cursor-pointer"
            >
              <LogOut className="h-4 w-4" />
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

interface AppShellProps {
  activeTab: AppTab;
  onTabChange: (tab: AppTab) => void;
  isMockMode: boolean;
  userSession: VyomUserSession | null;
  onSignOut: () => void;
  children: React.ReactNode;
}

export function AppShell({
  activeTab,
  onTabChange,
  isMockMode,
  userSession,
  onSignOut,
  children,
}: AppShellProps) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const meta = TAB_META[activeTab];

  const handleSelect = (tab: AppTab) => {
    onTabChange(tab);
    setMobileOpen(false);
  };

  return (
    <div className="flex min-h-screen w-full bg-[#FFF9F3] text-[#10152F]">
      {/* Desktop / Laptop Fixed Sidebar */}
      <aside className="hidden lg:flex lg:w-76 lg:shrink-0 lg:flex-col vyom-sidebar-gradient shadow-2xl">
        <SidebarBody
          activeTab={activeTab}
          onSelectTab={handleSelect}
          isMockMode={isMockMode}
          userSession={userSession}
          onSignOut={onSignOut}
        />
      </aside>

      {/* Main Content Shell */}
      <div className="relative flex min-w-0 flex-1 flex-col">
        {/* Soft Pastel Ambient Backdrop */}
        <div
          aria-hidden="true"
          className="pointer-events-none fixed inset-y-0 right-0 left-0 lg:left-76 -z-10 overflow-hidden"
        >
          <div className="absolute -top-24 right-10 h-80 w-80 rounded-full bg-[#F3EEFF] blur-3xl opacity-80" />
          <div className="absolute bottom-0 left-10 h-72 w-72 rounded-full bg-[#FFF3E8] blur-3xl opacity-90" />
          <div className="absolute top-1/2 right-1/3 h-64 w-64 rounded-full bg-[#E7FAF1]/50 blur-3xl" />
        </div>

        {/* Top Header Bar */}
        <header className="sticky top-0 z-30 border-b border-[#E7DCFF]/80 bg-[#FFF9F3]/90 backdrop-blur-md">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6 lg:px-8">
            <div className="flex min-w-0 items-center gap-3">
              {/* Mobile & Tablet Drawer Trigger */}
              <Sheet open={mobileOpen} onOpenChange={setMobileOpen}>
                <SheetTrigger asChild>
                  <Button
                    variant="outline"
                    size="icon"
                    className="lg:hidden shrink-0 border-[#E7DCFF] bg-white"
                    aria-label="Open navigation menu"
                  >
                    <Menu className="h-5 w-5 text-[#10152F]" />
                  </Button>
                </SheetTrigger>
                <SheetContent
                  side="left"
                  className="vyom-sidebar-gradient p-0 border-r-0"
                >
                  <SheetTitle className="sr-only">Vyom AI Navigation</SheetTitle>
                  <SidebarBody
                    activeTab={activeTab}
                    onSelectTab={handleSelect}
                    isMockMode={isMockMode}
                    userSession={userSession}
                    onSignOut={onSignOut}
                  />
                </SheetContent>
              </Sheet>

              {/* Mobile / Tablet Brand Mark */}
              <div className="lg:hidden shrink-0">
                <VyomLogo variant="on-light" size="sm" />
              </div>

              {/* Desktop Page Title */}
              <div className="hidden lg:block min-w-0">
                <div className="flex items-center gap-2.5">
                  <h1 className="truncate text-xl font-extrabold tracking-tight text-[#10152F]">
                    {meta.heading}
                  </h1>
                  <Badge variant="purple" className="shrink-0">
                    {meta.badge}
                  </Badge>
                </div>
                <p className="mt-0.5 truncate text-xs text-[#10152F]/65">
                  {meta.description}
                </p>
              </div>
            </div>

            {/* Right Header Quick-Tab Pills (Tablet/Mobile + Desktop Status) */}
            <div className="flex items-center gap-2">
              <div className="hidden sm:flex items-center rounded-2xl border border-[#E7DCFF] bg-white p-1 shadow-xs">
                {NAV_ITEMS.map((item) => {
                  const Icon = item.icon;
                  const active = activeTab === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => onTabChange(item.id)}
                      className={cn(
                        "inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-bold transition-all cursor-pointer",
                        active
                          ? "vyom-cta-gradient text-white shadow-sm"
                          : "text-[#10152F]/65 hover:bg-[#F3EEFF] hover:text-[#5527C8]"
                      )}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      <span>{item.label}</span>
                    </button>
                  );
                })}
              </div>

              <div className="hidden xl:flex items-center gap-2 rounded-xl border border-[#FFD5B5] bg-[#FFF3E8] px-3 py-1.5 text-xs font-semibold text-[#C8530A]">
                <span>Think. Create. Achieve.</span>
              </div>
            </div>
          </div>

          {/* Member 4 Workspace Controls Header Bar (Workspace Switcher, STEM/IELTS Toggle, Load Sample) */}
          <div className="border-t border-[#E7DCFF]/60 bg-white/70 px-4 py-2 sm:px-6 lg:px-8">
            <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <WorkspaceSwitcher />
                <ModeToggle />
              </div>
              <LoadSampleButton />
            </div>
          </div>

          {/* Mobile Compact Tab Switcher */}
          <div className="flex sm:hidden items-center gap-1.5 border-t border-[#E7DCFF]/60 bg-white/80 px-4 py-2">
            {NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onTabChange(item.id)}
                  className={cn(
                    "flex flex-1 items-center justify-center gap-1.5 rounded-xl py-2 text-xs font-bold transition-all cursor-pointer",
                    active
                      ? "vyom-cta-gradient text-white shadow-sm"
                      : "bg-[#F3EEFF]/60 text-[#10152F]/70"
                  )}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{item.label}</span>
                </button>
              );
            })}
          </div>
        </header>

        {/* Page Section Body */}
        <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-5 sm:px-6 lg:px-8 lg:py-6">
          {/* Mobile/Tablet Heading */}
          <div className="mb-4 lg:hidden">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-lg font-extrabold tracking-tight text-[#10152F]">
                {meta.heading}
              </h1>
              <Badge variant="purple">{meta.badge}</Badge>
            </div>
            <p className="mt-1 text-xs text-[#10152F]/65">{meta.description}</p>
          </div>

          {children}
        </main>
      </div>
    </div>
  );
}
