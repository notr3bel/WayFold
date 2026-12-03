"use client";

import { useQuery } from "@tanstack/react-query";
import { Activity } from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { intentsApi } from "@/services/intents";

export function PerformanceInsightsCard() {
  const insightsQuery = useQuery({
    queryKey: ["workflow-insights"],
    queryFn: () => intentsApi.getWorkflowInsights(),
  });

  const std = insightsQuery.data?.standard_workflows;
  const sim = insightsQuery.data?.simulated_fault_experiments;

  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center justify-between gap-2 pb-2">
        <div className="flex items-center gap-2">
          <Activity className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
          <CardTitle className="text-sm">Workflow Execution & Recovery Insights</CardTitle>
        </div>
        <span className="font-mono text-[10px] uppercase text-[var(--wf-text-muted)]">
          Persisted Telemetry
        </span>
      </CardHeader>
      <CardContent className="space-y-3 text-xs">
        {insightsQuery.isLoading ? (
          <p className="text-[var(--wf-text-muted)]">Loading persisted execution metrics...</p>
        ) : insightsQuery.isError ? (
          <p className="text-[var(--wf-error)]">Unable to load workflow insights.</p>
        ) : !std || std.executed_workflows === 0 ? (
          <p className="text-[var(--wf-text-muted)]">
            No executed workflows recorded yet. Execute a workflow to populate observed latency,
            recovery, and checkpoint metrics.
          </p>
        ) : (
          <>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
              <InsightTile
                label="Success Rate"
                value={std.success_rate_pct !== null ? `${std.success_rate_pct}%` : "—"}
                tooltip={`${std.completed_workflows}/${std.executed_workflows} executed workflows completed (excludes planned, cancelled, and active runs).`}
              />
              <InsightTile
                label="Recovery Rate"
                value={
                  std.recovery_success_rate_pct !== null
                    ? `${std.recovery_success_rate_pct}%`
                    : "—"
                }
                tooltip={`${std.recovered_workflows} recovered out of faulted executed workflows.`}
              />
              <InsightTile
                label="Median Execution"
                value={std.median_execution_ms !== null ? `${std.median_execution_ms}ms` : "—"}
                tooltip="Median wall-clock execution duration across executed workflows."
              />
              <InsightTile
                label="Median Planning"
                value={std.median_planning_ms !== null ? `${std.median_planning_ms}ms` : "—"}
                tooltip="Median planning duration across workflows in sample window."
              />
              <InsightTile
                label="Retry Attempts"
                value={String(std.total_retry_attempts)}
                tooltip="Total bounded retry attempts across standard executed workflows."
              />
              <InsightTile
                label="Checkpoint Reuses"
                value={String(std.total_checkpoint_reuses)}
                tooltip="Total verified step checkpoints reused during workflow resumption."
              />
            </div>
            <p className="text-[11px] text-[var(--wf-text-muted)]">
              Sample window: {std.executed_workflows} executed / {std.total_workflows} standard
              workflows (up to {insightsQuery.data?.sample_window_limit ?? 500} most recent).
              Planned, cancelled, and active runs are excluded from success/recovery rates.
            </p>
          </>
        )}

        {sim && sim.executed_workflows > 0 ? (
          <p className="border-t border-[var(--wf-border)] pt-2 text-[11px] text-[var(--wf-text-muted)]">
            Simulated fault experiments (separated from standard metrics):{" "}
            {sim.executed_workflows} run(s), {sim.recovered_workflows} recovered,{" "}
            {sim.total_retry_attempts} retry attempt(s).
          </p>
        ) : null}
      </CardContent>
    </Card>
  );
}

function InsightTile({
  label,
  value,
  tooltip,
}: {
  label: string;
  value: string;
  tooltip?: string;
}) {
  return (
    <div
      title={tooltip}
      className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/70 p-2.5"
    >
      <p className="text-[10px] font-medium uppercase text-[var(--wf-text-muted)]">{label}</p>
      <p className="mt-1 font-mono text-sm font-semibold text-[var(--wf-text)]">{value}</p>
    </div>
  );
}
