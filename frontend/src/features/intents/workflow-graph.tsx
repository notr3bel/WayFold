"use client";

import { ArrowRight, GitBranch, List, Lock, ShieldCheck } from "lucide-react";
import { useState } from "react";

import { cn } from "@/lib/utils";
import type { WorkflowStepExecutionResult, WorkflowStepPlan } from "@/types/intent";

interface WorkflowGraphProps {
  steps: WorkflowStepPlan[];
  parallelGroups: string[][];
  selectedStepKey: string | null;
  onSelectStep: (stepKey: string) => void;
  stepResults?: WorkflowStepExecutionResult[];
  liveStatuses?: Record<string, { status: string; duration_ms?: number | null }>;
}

export function WorkflowGraph({
  steps,
  parallelGroups,
  selectedStepKey,
  onSelectStep,
  stepResults,
  liveStatuses,
}: WorkflowGraphProps) {
  const [viewMode, setViewMode] = useState<"dag" | "list">("dag");
  const stepMap = new Map(steps.map((s) => [s.step_key, s]));
  const resultMap = new Map((stepResults ?? []).map((r) => [r.step_key, r]));

  function getExecBadge(stepKey: string) {
    const live = liveStatuses?.[stepKey];
    if (live) return live;
    const res = resultMap.get(stepKey);
    if (res) return { status: res.status, duration_ms: res.duration_ms };
    return null;
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="font-heading text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
          Execution Stages — Topological Waves ({steps.length} steps, {parallelGroups.length} stages)
        </span>
        <div
          role="group"
          aria-label="Workflow visualization mode"
          className="inline-flex rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-0.5"
        >
          <button
            type="button"
            onClick={() => setViewMode("dag")}
            aria-pressed={viewMode === "dag"}
            className={cn(
              "inline-flex items-center gap-1 rounded-[6px] px-2.5 py-1 text-xs font-medium",
              viewMode === "dag"
                ? "bg-[var(--wf-surface)] text-[var(--wf-primary)]"
                : "text-[var(--wf-text-muted)] hover:text-[var(--wf-text)]"
            )}
          >
            <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
            DAG
          </button>
          <button
            type="button"
            onClick={() => setViewMode("list")}
            aria-pressed={viewMode === "list"}
            className={cn(
              "inline-flex items-center gap-1 rounded-[6px] px-2.5 py-1 text-xs font-medium",
              viewMode === "list"
                ? "bg-[var(--wf-surface)] text-[var(--wf-primary)]"
                : "text-[var(--wf-text-muted)] hover:text-[var(--wf-text)]"
            )}
          >
            <List className="h-3.5 w-3.5" aria-hidden="true" />
            Ordered List
          </button>
        </div>
      </div>

      {viewMode === "dag" ? (
        <div className="overflow-x-auto rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 p-4">
          <div className="flex min-w-max items-stretch gap-4">
            {parallelGroups.map((group, waveIdx) => (
              <div key={waveIdx} className="flex items-center gap-4">
                <div className="flex flex-col justify-center gap-2.5">
                  <span className="font-mono text-[10px] font-medium uppercase tracking-wider text-[var(--wf-text-muted)]">
                    Stage {waveIdx + 1}
                    {group.length > 1 ? " (Parallel)" : ""}
                  </span>
                  {group.map((stepKey) => {
                    const step = stepMap.get(stepKey);
                    if (!step) return null;
                    const selected = selectedStepKey === step.step_key;
                    const blocked = step.planning_status === "blocked_by_policy";
                    const execBadge = getExecBadge(step.step_key);

                    return (
                      <button
                        key={step.step_key}
                        type="button"
                        onClick={() => onSelectStep(step.step_key)}
                        aria-pressed={selected}
                        className={cn(
                          "w-56 rounded-[8px] border p-3 text-left transition-colors focus-visible:outline-2 focus-visible:outline-[#173E43]",
                          selected
                            ? "border-[var(--wf-primary)] bg-[var(--wf-selected)]"
                            : "border-[var(--wf-border)] bg-[var(--wf-surface)] hover:border-[#39777D]",
                          blocked && "border-[var(--wf-error)]/50 bg-[var(--wf-error)]/5"
                        )}
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-mono text-[10px] font-medium text-[var(--wf-text-muted)]">
                            #{step.step_index + 1} • {step.action_id}
                          </span>
                          {blocked ? (
                            <Lock
                              className="h-3.5 w-3.5 shrink-0 text-[var(--wf-error)]"
                              aria-label="Blocked by policy"
                            />
                          ) : (
                            <ShieldCheck
                              className="h-3.5 w-3.5 shrink-0 text-[var(--wf-success)]"
                              aria-label="Policy permitted"
                            />
                          )}
                        </div>
                        <p className="mt-1 font-heading text-xs font-semibold text-[var(--wf-text)]">
                          {step.action_name}
                        </p>
                        <p className="mt-1 truncate font-mono text-[10px] text-[var(--wf-text-muted)]">
                          {step.depends_on.length > 0
                            ? `After: ${step.depends_on.join(", ")}`
                            : "Root step"}
                        </p>
                        <div className="mt-2 flex items-center justify-between text-[10px]">
                          <span
                            className={cn(
                              "rounded-[4px] px-1.5 py-0.5 font-mono uppercase",
                              execBadge
                                ? execBadge.status === "succeeded"
                                  ? "bg-[var(--wf-success)]/15 text-[var(--wf-success)]"
                                  : execBadge.status === "running"
                                    ? "bg-[var(--wf-info)]/15 text-[var(--wf-info)]"
                                    : execBadge.status === "failed"
                                      ? "bg-[var(--wf-error)]/15 text-[var(--wf-error)]"
                                      : "bg-[var(--wf-surface-muted)] text-[var(--wf-text-muted)]"
                                : step.risk_level === "high"
                                  ? "bg-[var(--wf-error)]/10 text-[var(--wf-error)]"
                                  : step.risk_level === "medium"
                                    ? "bg-[var(--wf-warning)]/10 text-[var(--wf-warning)]"
                                    : "bg-[var(--wf-success)]/10 text-[var(--wf-success)]"
                            )}
                          >
                            {execBadge ? execBadge.status : `${step.risk_level} risk`}
                          </span>
                          <span className="font-mono text-[var(--wf-text-muted)]">
                            {execBadge && execBadge.duration_ms !== null && execBadge.duration_ms !== undefined
                              ? `${execBadge.duration_ms}ms`
                              : step.is_read_only
                                ? "read-only"
                                : "mutation"}
                          </span>
                        </div>
                      </button>
                    );
                  })}
                </div>
                {waveIdx < parallelGroups.length - 1 ? (
                  <ArrowRight
                    className="h-4 w-4 shrink-0 text-[var(--wf-text-muted)]"
                    aria-hidden="true"
                  />
                ) : null}
              </div>
            ))}
          </div>
        </div>
      ) : (
        <ol className="divide-y divide-[var(--wf-border)] rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)]">
          {steps.map((step) => {
            const selected = selectedStepKey === step.step_key;
            return (
              <li key={step.step_key}>
                <button
                  type="button"
                  onClick={() => onSelectStep(step.step_key)}
                  aria-pressed={selected}
                  className={cn(
                    "flex w-full items-center justify-between gap-3 px-4 py-3 text-left text-xs hover:bg-[var(--wf-hover)]",
                    selected && "bg-[var(--wf-selected)]"
                  )}
                >
                  <div>
                    <span className="font-mono font-semibold text-[var(--wf-primary)]">
                      {step.step_index + 1}. {step.action_name}
                    </span>
                    <p className="mt-0.5 text-[var(--wf-text-muted)]">
                      {step.depends_on.length > 0
                        ? `Depends on: ${step.depends_on.join(", ")}`
                        : "Root step (no dependencies)"}
                    </p>
                  </div>
                  <span className="font-mono text-[11px] uppercase text-[var(--wf-text-muted)]">
                    {step.risk_level}
                  </span>
                </button>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
