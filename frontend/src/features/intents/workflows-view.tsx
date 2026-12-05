"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Search } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import {
  EmptyState,
  ErrorState,
  PaginationBar,
  TableSkeleton,
} from "@/components/shared/state-views";
import { Card } from "@/components/ui/card";
import { Dialog } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { PerformanceInsightsCard } from "@/features/intents/performance-insights-card";
import { WorkflowPlanPreview } from "@/features/intents/workflow-plan-preview";
import { useDebounce } from "@/hooks/use-debounce";
import { formatIstDateTime } from "@/lib/format";
import { QUERY_STALE_TIMES, sameFilterPlaceholderData } from "@/lib/query-policies";
import { cn } from "@/lib/utils";
import { intentsApi } from "@/services/intents";

import type { WorkflowStatus } from "@/types/intent";

const WORKFLOW_STATUS_OPTIONS: Array<{ value: WorkflowStatus; label: string }> = [
  { value: "planned", label: "Planned" },
  { value: "awaiting_approval", label: "Awaiting Approval" },
  { value: "running", label: "Running" },
  { value: "recovering", label: "Recovering" },
  { value: "interrupted", label: "Interrupted" },
  { value: "completed", label: "Completed" },
  { value: "partially_completed", label: "Partially Completed" },
  { value: "failed", label: "Failed" },
  { value: "cancelled", label: "Cancelled" },
  { value: "rejected", label: "Rejected" },
  { value: "expired", label: "Expired" },
];

export function WorkflowsView() {
  const [page, setPage] = useState(1);
  const [searchInput, setSearchInput] = useState("");
  const debouncedSearch = useDebounce(searchInput, 300);
  const [statusFilter, setStatusFilter] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const listQuery = useQuery({
    queryKey: ["workflows", page, debouncedSearch, statusFilter],
    queryFn: () =>
      intentsApi.listWorkflows({
        page,
        page_size: 20,
        search: debouncedSearch || undefined,
        status: statusFilter || undefined,
      }),
    staleTime: QUERY_STALE_TIMES.workflows,
    placeholderData: (prevData, prevQuery) =>
      sameFilterPlaceholderData(prevData, prevQuery, [
        "workflows",
        debouncedSearch,
        statusFilter,
      ]),
  });

  const detailQuery = useQuery({
    queryKey: ["workflow", selectedId],
    queryFn: () => intentsApi.getWorkflow(selectedId!),
    enabled: Boolean(selectedId),
  });

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)]">
          Workflows
        </h1>
        <p className="mt-1 text-sm text-[var(--wf-text-muted)]">
          Persisted intent plans, dependency graphs, execution runs, and verification diagnostics.
        </p>
      </div>

      <PerformanceInsightsCard />

      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:max-w-2xl">
          <div className="relative">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--wf-text-muted)]"
              aria-hidden="true"
            />
            <Input
              value={searchInput}
              onChange={(e) => {
                setSearchInput(e.target.value);
                setPage(1);
              }}
              aria-label="Search workflows"
              placeholder="Search objective or model..."
              className="pl-9"
            />
          </div>

          <select
            aria-label="Filter workflows by status"
            value={statusFilter}
            onChange={(e) => {
              setStatusFilter(e.target.value);
              setPage(1);
            }}
            className="h-9 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 text-sm text-[var(--wf-text)]"
          >
            <option value="">All statuses</option>
            {WORKFLOW_STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </Card>

      {listQuery.isError ? (
        <ErrorState message={listQuery.error.message} onRetry={() => listQuery.refetch()} />
      ) : (
        <Card>
          {listQuery.isLoading ? (
            <TableSkeleton rows={6} />
          ) : (listQuery.data?.items ?? []).length === 0 ? (
            <EmptyState
              title="No workflow plans yet"
              description="Use the intent command bar on the Overview page to compile and persist a validated workflow plan."
            />
          ) : (
            <>
              <div className="overflow-x-auto">
                <table className="wf-table w-full border-collapse text-left text-sm">
                  <thead>
                    <tr className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)]/70 text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                      <th className="px-5 py-3">Objective</th>
                      <th className="px-5 py-3">Creator</th>
                      <th className="px-5 py-3">Status</th>
                      <th className="px-5 py-3">Risk</th>
                      <th className="px-5 py-3 text-right">Actions</th>
                      <th
                        className="px-5 py-3 text-right"
                        title="Intent compilation + deterministic planning latency (ms)"
                      >
                        Plan Latency
                      </th>
                      <th className="px-5 py-3 text-right">Created</th>
                      <th className="px-5 py-3 text-right">Workspace</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--wf-border)]">
                    {listQuery.data!.items.map((wf) => (
                      <tr
                        key={wf.id}
                        onClick={() => {
                          if (!listQuery.isPlaceholderData) setSelectedId(wf.id);
                        }}
                        className={
                          listQuery.isPlaceholderData
                            ? "cursor-wait opacity-60"
                            : "cursor-pointer hover:bg-[var(--wf-selected)]/40"
                        }
                      >
                        <td className="max-w-md truncate px-5 py-3 font-medium text-[var(--wf-text)]">
                          {wf.intent_text}
                        </td>
                        <td className="px-5 py-3 font-mono text-xs text-[var(--wf-text-muted)]">
                          {wf.initiator_email ?? "—"}
                        </td>
                        <td className="px-5 py-3">
                          <span
                            className={cn(
                              "inline-flex rounded-[6px] border px-2 py-0.5 font-mono text-[11px] font-medium uppercase",
                              wf.status === "planned"
                                ? "border-[var(--wf-success)]/30 bg-[var(--wf-success)]/10 text-[var(--wf-success)]"
                                : "border-[var(--wf-text-muted)]/30 bg-[var(--wf-surface-muted)] text-[var(--wf-text-muted)]"
                            )}
                          >
                            {wf.status}
                          </span>
                        </td>
                        <td className="px-5 py-3 font-mono text-xs uppercase text-[var(--wf-text-muted)]">
                          {wf.risk_level}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-text)]">
                          {wf.action_count}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-text-muted)]">
                          {wf.planning_latency_ms !== null ? `${wf.planning_latency_ms}ms` : "—"}
                        </td>
                        <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-text-muted)]">
                          {formatIstDateTime(wf.created_at)}
                        </td>
                        <td
                          className="px-5 py-3 text-right"
                          onClick={(e) => e.stopPropagation()}
                        >
                          {wf.status === "completed" || wf.status === "partially_completed" ? (
                            <Link
                              href={`/workflows/${wf.id}`}
                              className="inline-flex items-center gap-1 font-mono text-xs font-medium text-[var(--wf-primary)] hover:underline"
                            >
                              Open
                              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                            </Link>
                          ) : wf.status === "interrupted" ||
                            wf.status === "failed" ||
                            wf.status === "recovering" ? (
                            <button
                              type="button"
                              disabled={listQuery.isPlaceholderData}
                              onClick={() => {
                                if (!listQuery.isPlaceholderData) setSelectedId(wf.id);
                              }}
                              className="font-mono text-xs font-medium text-[var(--wf-primary)] hover:underline disabled:cursor-wait disabled:opacity-50"
                            >
                              Inspect
                            </button>
                          ) : (
                            <span className="font-mono text-xs text-[var(--wf-text-muted)]">—</span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <PaginationBar
                page={listQuery.data!.pagination.page}
                totalPages={listQuery.data!.pagination.total_pages}
                totalItems={listQuery.data!.pagination.total_items}
                onPageChange={setPage}
                isUpdating={listQuery.isPlaceholderData}
              />
            </>
          )}
        </Card>
      )}

      <Dialog
        open={Boolean(selectedId)}
        onClose={() => setSelectedId(null)}
        title="Workflow Plan Detail"
        subtitle={selectedId ?? undefined}
        className="max-w-4xl"
      >
        {detailQuery.isLoading ? (
          <TableSkeleton rows={4} />
        ) : detailQuery.isError ? (
          <ErrorState message={detailQuery.error.message} />
        ) : detailQuery.data ? (
          <WorkflowPlanPreview
            key={detailQuery.data.workflow_id}
            plan={detailQuery.data}
            onCancelled={() => detailQuery.refetch()}
          />
        ) : null}
      </Dialog>
    </div>
  );
}
