"use client";

import { useQuery } from "@tanstack/react-query";
import { BrainCircuit, Compass, Layers, RefreshCw, Terminal } from "lucide-react";
import Link from "next/link";
import { useState, type KeyboardEvent } from "react";

import { ErrorState } from "@/components/shared/state-views";
import { Skeleton } from "@/components/ui/skeleton";
import { CapabilityExplorerTab } from "@/features/intelligence/capability-explorer-tab";
import { EngineOverviewTab } from "@/features/intelligence/engine-overview-tab";
import { ExecutionRecoveryTab } from "@/features/intelligence/execution-recovery-tab";
import { IntentPlaygroundTab } from "@/features/intelligence/intent-playground-tab";
import { cn } from "@/lib/utils";
import { QUERY_STALE_TIMES } from "@/lib/query-policies";
import { intentsApi } from "@/services/intents";

type StudioTabId = "overview" | "playground" | "capabilities" | "recovery";

const STUDIO_TABS: Array<{ id: StudioTabId; label: string; Icon: typeof Layers }> = [
  { id: "overview", label: "Engine Overview", Icon: Layers },
  { id: "playground", label: "Intent Playground", Icon: Terminal },
  { id: "capabilities", label: "Capability Explorer", Icon: Compass },
  { id: "recovery", label: "Execution & Recovery", Icon: RefreshCw },
];

export function IntelligenceStudioView() {
  const [activeTab, setActiveTab] = useState<StudioTabId>("overview");

  const studioQuery = useQuery({
    queryKey: ["intelligence", "studio-metadata"],
    queryFn: () => intentsApi.getStudioMetadata(),
    staleTime: QUERY_STALE_TIMES.studioMetadata,
  });

  function handleTabKeyDown(e: KeyboardEvent<HTMLButtonElement>, currentIdx: number) {
    let nextIdx: number | null = null;
    if (e.key === "ArrowRight") {
      nextIdx = (currentIdx + 1) % STUDIO_TABS.length;
    } else if (e.key === "ArrowLeft") {
      nextIdx = (currentIdx - 1 + STUDIO_TABS.length) % STUDIO_TABS.length;
    } else if (e.key === "Home") {
      nextIdx = 0;
    } else if (e.key === "End") {
      nextIdx = STUDIO_TABS.length - 1;
    }
    if (nextIdx !== null) {
      e.preventDefault();
      const target = STUDIO_TABS[nextIdx];
      if (!target) return;
      setActiveTab(target.id);
      document.getElementById(`studio-tab-${target.id}`)?.focus();
    }
  }

  return (
    <div className="space-y-6">
      <div className="space-y-2">
        <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-[var(--wf-text-muted)]">
          <Link href="/overview" className="hover:text-[var(--wf-text)]">
            Overview
          </Link>
          <span aria-hidden="true">/</span>
          <span className="font-medium text-[var(--wf-text)]">Intelligence Studio</span>
        </nav>

        <div className="flex flex-wrap items-center gap-2.5">
          <BrainCircuit className="h-5 w-5 text-[var(--wf-primary)]" aria-hidden="true" />
          <h1 className="font-heading text-xl font-semibold tracking-tight text-[var(--wf-text)]">
            Intelligence Studio
          </h1>
        </div>
        <p className="max-w-3xl text-sm text-[var(--wf-text-secondary)]">
          Inspect Wayfold&apos;s AI-assisted intent compiler, deterministic DAG planner,
          role-evaluated capability registry, and persisted execution recovery mechanisms.
        </p>
      </div>

      <div
        role="tablist"
        aria-label="Intelligence Studio sections"
        className="flex flex-wrap gap-1.5 rounded-[10px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-1.5"
      >
        {STUDIO_TABS.map((tab, idx) => {
          const Icon = tab.Icon;
          const selected = activeTab === tab.id;
          return (
            <button
              key={tab.id}
              id={`studio-tab-${tab.id}`}
              type="button"
              role="tab"
              aria-selected={selected}
              aria-controls={`studio-panel-${tab.id}`}
              tabIndex={selected ? 0 : -1}
              onClick={() => setActiveTab(tab.id)}
              onKeyDown={(e) => handleTabKeyDown(e, idx)}
              className={cn(
                "inline-flex items-center gap-2 rounded-[8px] px-3 py-2 text-xs font-medium transition-colors",
                selected
                  ? "bg-[var(--wf-selected)] text-[var(--wf-primary)]"
                  : "text-[var(--wf-text-secondary)] hover:bg-[var(--wf-hover)] hover:text-[var(--wf-text)]"
              )}
            >
              <Icon className="h-3.5 w-3.5" aria-hidden="true" />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      {studioQuery.isLoading ? (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3" aria-label="Loading Intelligence Studio metadata">
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
          <Skeleton className="h-28 w-full" />
        </div>
      ) : studioQuery.isError ? (
        <ErrorState
          message={
            studioQuery.error instanceof Error
              ? studioQuery.error.message
              : "Failed to load Intelligence Studio metadata."
          }
          onRetry={() => studioQuery.refetch()}
        />
      ) : studioQuery.data ? (
        <div
          role="tabpanel"
          id={`studio-panel-${activeTab}`}
          aria-labelledby={`studio-tab-${activeTab}`}
        >
          {activeTab === "overview" ? (
            <EngineOverviewTab engine={studioQuery.data.engine} />
          ) : null}
          {activeTab === "playground" ? <IntentPlaygroundTab /> : null}
          {activeTab === "capabilities" ? (
            <CapabilityExplorerTab
              capabilities={studioQuery.data.capabilities}
              effectiveRole={studioQuery.data.engine.effective_role}
            />
          ) : null}
          {activeTab === "recovery" ? <ExecutionRecoveryTab /> : null}
        </div>
      ) : null}
    </div>
  );
}
