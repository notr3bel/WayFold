"use client";

import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, FlaskConical, Info, ShieldCheck } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { EmptyState, ErrorState } from "@/components/shared/state-views";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatUtcDateTime } from "@/lib/format";
import { QUERY_STALE_TIMES } from "@/lib/query-policies";
import { intentsApi } from "@/services/intents";

export function ImpactLabTab() {
  const evidenceQuery = useQuery({
    queryKey: ["intelligence", "impact-evidence"],
    queryFn: () => intentsApi.getImpactEvidence(),
    staleTime: QUERY_STALE_TIMES.impactEvidence,
    gcTime: QUERY_STALE_TIMES.impactEvidence,
  });

  const insightsQuery = useQuery({
    queryKey: ["workflows", "insights", "impact-lab"],
    queryFn: () => intentsApi.getWorkflowInsights(),
    staleTime: QUERY_STALE_TIMES.workflows,
  });

  if (evidenceQuery.isLoading) {
    return (
      <div className="space-y-4" aria-label="Loading Impact Lab evidence">
        <Skeleton className="h-28 w-full" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (evidenceQuery.isError) {
    return (
      <ErrorState
        message={
          evidenceQuery.error instanceof Error
            ? evidenceQuery.error.message
            : "Failed to load Impact Lab evidence."
        }
        onRetry={() => evidenceQuery.refetch()}
      />
    );
  }

  const evidence = evidenceQuery.data?.available ? evidenceQuery.data.evidence : null;

  if (!evidence) {
    return (
      <EmptyState
        title="No benchmark evidence artifact available"
        description="Run `python -m scripts.benchmark_impact_lab` in the backend environment to generate `docs/benchmarks/impact_evidence.json`."
      />
    );
  }

  const comparable = evidence.scenarios.filter(
    (s) => s.manual_interactions !== null && s.intent_interactions !== null
  );
  const avgReduction =
    comparable.length > 0
      ? (
          comparable.reduce((sum, s) => sum + (s.interaction_reduction_pct ?? 0), 0) /
          comparable.length
        ).toFixed(1)
      : null;

  const outcomeChecked = evidence.scenarios.filter((s) => s.outcome.matched !== null);
  const outcomeMatched = outcomeChecked.filter((s) => s.outcome.matched === true).length;
  const comparableOutcomeChecked = outcomeChecked.filter((s) => s.outcome.comparable_to_manual);
  const comparableOutcomeMatched = comparableOutcomeChecked.filter(
    (s) => s.outcome.matched === true
  ).length;
  const isDeterministicMode = evidence.execution_mode.includes("deterministic");

  const chartData = comparable.map((s) => ({
    name: s.scenario_name.replace(/^Scenario \d+ — /, ""),
    Manual: s.manual_interactions,
    "Intent-Native": s.intent_interactions,
  }));

  const recoveryScenarios = evidence.scenarios.filter((s) => s.reliability !== null);
  const plannerBench = evidence.scenarios.find((s) => s.category === "planner_microbenchmark");

  return (
    <div className="space-y-6">
      {/* 1. Methodology & Provenance Header */}
      <Card>
        <CardHeader className="pb-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <FlaskConical className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
              <CardTitle className="text-sm">Reproducible Engineering Evidence</CardTitle>
            </div>
            <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[11px] text-[var(--wf-text-muted)]">
              {evidence.execution_mode} · baseline commit {evidence.source_commit}
            </span>
          </div>
        </CardHeader>
        <CardContent className="space-y-2 pt-2 text-xs text-[var(--wf-text-secondary)]">
          <p>
            <strong className="text-[var(--wf-text)]">Dataset:</strong>{" "}
            {evidence.dataset_description}
          </p>
          <p>
            <strong className="text-[var(--wf-text)]">Generated:</strong>{" "}
            <span className="font-mono">{formatUtcDateTime(evidence.generated_at_utc)}</span> ·{" "}
            <strong className="text-[var(--wf-text)]">Units:</strong> {evidence.measurement_units}
          </p>
        </CardContent>
      </Card>

      {/* 2. Summary KPIs */}
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Card>
          <CardContent className="p-4">
            <p className="text-[11px] font-medium uppercase tracking-wide text-[var(--wf-text-muted)]">
              Avg Interaction Reduction
            </p>
            <p className="mt-1 font-heading text-xl font-semibold text-[var(--wf-primary)]">
              {avgReduction !== null ? `${avgReduction}%` : "N/A"}
            </p>
            <p className="mt-1 text-xs text-[var(--wf-text-secondary)]">
              Across {comparable.length} comparable scenarios (measured)
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <p className="text-[11px] font-medium uppercase tracking-wide text-[var(--wf-text-muted)]">
              Outcome Equivalence
            </p>
            <p className="mt-1 font-heading text-xl font-semibold text-[var(--wf-success)]">
              {comparableOutcomeMatched} / {comparableOutcomeChecked.length} comparable matched
            </p>
            <p className="mt-1 text-xs text-[var(--wf-text-secondary)]">
              {outcomeMatched} / {outcomeChecked.length} total benchmark invariant checks passed
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <p className="text-[11px] font-medium uppercase tracking-wide text-[var(--wf-text-muted)]">
              Planner Microbenchmark
            </p>
            <p className="mt-1 font-mono text-xl font-semibold text-[var(--wf-text)]">
              {plannerBench?.timings.planner_ms ?? "—"} ms
            </p>
            <p className="mt-1 text-xs text-[var(--wf-text-secondary)]">
              Median (p95: {plannerBench?.p95_end_to_end_ms ?? "—"} ms, n=
              {plannerBench?.sample_count ?? 0})
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4">
            <p className="text-[11px] font-medium uppercase tracking-wide text-[var(--wf-text-muted)]">
              Live Tenant Telemetry
            </p>
            <p className="mt-1 font-heading text-xl font-semibold text-[var(--wf-text)]">
              {insightsQuery.data ? insightsQuery.data.standard_workflows.completed_workflows : "—"}
            </p>
            <p className="mt-1 text-xs text-[var(--wf-text-secondary)]">
              {insightsQuery.data?.standard_workflows.median_execution_ms != null
                ? `Completed runs (median ${insightsQuery.data.standard_workflows.median_execution_ms}ms) · separate from benchmark`
                : "From WorkflowInsights API (separate from benchmark)"}
            </p>
          </CardContent>
        </Card>
      </div>

      {/* 3. Manual vs Intent-Native Interaction Chart */}
      {chartData.length > 0 ? (
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">
              Discrete Interaction Count (Comparable Scenarios)
            </CardTitle>
          </CardHeader>
          <CardContent className="h-64 pt-2">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid stroke="var(--wf-chart-grid)" strokeDasharray="3 3" />
                <XAxis
                  dataKey="name"
                  tick={{ fill: "var(--wf-chart-axis)", fontSize: 11 }}
                  axisLine={{ stroke: "var(--wf-chart-grid)" }}
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fill: "var(--wf-chart-axis)", fontSize: 11 }}
                  axisLine={{ stroke: "var(--wf-chart-grid)" }}
                />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "var(--wf-chart-tooltip-bg)",
                    borderColor: "var(--wf-chart-tooltip-border)",
                    color: "var(--wf-text)",
                    fontSize: "12px",
                  }}
                />
                <Legend wrapperStyle={{ fontSize: "12px" }} />
                <Bar dataKey="Manual" fill="var(--wf-chart-3)" radius={[4, 4, 0, 0]} />
                <Bar dataKey="Intent-Native" fill="var(--wf-chart-1)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </CardContent>
        </Card>
      ) : null}

      {/* 4. Scenario Comparison & Latency Table */}
      <Card>
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">
            Scenario Measurements, Latency Breakdown &amp; Optimization Estimates
          </CardTitle>
        </CardHeader>
        <CardContent
          tabIndex={0}
          aria-label="Scenario measurements and latency table"
          className="overflow-x-auto p-0 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[var(--wf-focus-ring)]"
        >
          <table className="wf-table w-full text-left text-xs">
            <thead className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)]/60 text-[11px] uppercase text-[var(--wf-text-muted)]">
              <tr>
                <th className="px-4 py-2.5">Scenario</th>
                <th className="px-3 py-2.5">n</th>
                <th className="px-3 py-2.5">Manual / Intent</th>
                <th className="px-3 py-2.5">Reduction</th>
                <th className="px-3 py-2.5">
                  {isDeterministicMode ? "Compile (Det.) / Plan / Exec / Total" : "Compile / Plan / Exec / Total"}
                </th>
                <th className="px-3 py-2.5">Optimization (Est.)</th>
                <th className="px-4 py-2.5">Outcome</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--wf-border)]">
              {evidence.scenarios.map((sc) => (
                <tr key={sc.scenario_id} className="hover:bg-[var(--wf-hover)]/50">
                  <td className="px-4 py-2.5 font-medium text-[var(--wf-text)]">
                    {sc.scenario_name}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[var(--wf-text-muted)]">
                    {sc.sample_count}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[var(--wf-text)]">
                    {sc.manual_interactions !== null ? sc.manual_interactions : "N/A"} /{" "}
                    {sc.intent_interactions !== null ? sc.intent_interactions : "—"}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[var(--wf-primary)]">
                    {sc.interaction_reduction_pct !== null
                      ? `${sc.interaction_reduction_pct}%`
                      : "N/A"}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[11px] text-[var(--wf-text-secondary)]">
                    {sc.timings.ai_compile_ms ?? "—"} / {sc.timings.planner_ms ?? "—"} /{" "}
                    {sc.timings.execution_ms ?? "—"} / {sc.timings.end_to_end_ms ?? "—"} ms
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[11px] text-[var(--wf-text-secondary)]">
                    {sc.optimization
                      ? `${sc.optimization.optimized_action_count} steps · ${sc.optimization.parallel_stages} waves · ~${sc.optimization.estimated_db_round_trip_savings} est. saved`
                      : "—"}
                  </td>
                  <td className="px-4 py-2.5">
                    {sc.outcome.matched === true ? (
                      <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[var(--wf-success)]">
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Matched
                      </span>
                    ) : sc.outcome.comparable_to_manual ? (
                      <span className="font-mono text-[11px] text-[var(--wf-error)]">Mismatch</span>
                    ) : (
                      <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                        Expansion
                      </span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </CardContent>
      </Card>

      {/* 5. Reliability Evidence */}
      {recoveryScenarios.length > 0 ? (
        <Card>
          <CardHeader className="pb-2">
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-[var(--wf-success)]" aria-hidden="true" />
              <CardTitle className="text-sm">Controlled Reliability Evidence</CardTitle>
            </div>
          </CardHeader>
          <CardContent className="space-y-2 pt-2 text-xs">
            {recoveryScenarios.map((sc) => (
              <div
                key={sc.scenario_id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 p-3"
              >
                <div>
                  <p className="font-medium text-[var(--wf-text)]">{sc.scenario_name}</p>
                  <p className="mt-0.5 text-[var(--wf-text-secondary)]">{sc.outcome.notes}</p>
                </div>
                <div className="flex flex-wrap gap-2 font-mono text-[11px] text-[var(--wf-text)]">
                  <span>Retries: {sc.reliability?.retry_attempts ?? 0}</span>
                  <span>Recovered: {sc.reliability?.recovered_count ?? 0}</span>
                  <span>Duplicates: {sc.reliability?.duplicate_mutations ?? 0}</span>
                  <span>Verify: {sc.reliability?.verification_status ?? "—"}</span>
                </div>
              </div>
            ))}
          </CardContent>
        </Card>
      ) : null}

      {/* 6. Methodology & Limitations */}
      <Card>
        <CardHeader className="pb-2">
          <div className="flex items-center gap-2">
            <Info className="h-4 w-4 text-[var(--wf-info)]" aria-hidden="true" />
            <CardTitle className="text-sm">Methodology &amp; Disclosed Limitations</CardTitle>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-4 pt-2 text-xs md:grid-cols-2">
          <div>
            <p className="font-heading font-semibold text-[var(--wf-text)]">Methodology Notes</p>
            <ul className="mt-1.5 list-inside list-disc space-y-1 text-[var(--wf-text-secondary)]">
              {evidence.methodology_notes.map((n) => (
                <li key={n}>{n}</li>
              ))}
            </ul>
          </div>
          <div>
            <p className="font-heading font-semibold text-[var(--wf-text)]">Limitations</p>
            <ul className="mt-1.5 list-inside list-disc space-y-1 text-[var(--wf-text-secondary)]">
              {evidence.limitations.map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
