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
import { useDebounce } from "@/hooks/use-debounce";
import { formatUtcDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import { intentsApi } from "@/services/intents";
import type { AuditLogItem } from "@/types/intent";

export function AuditTrailView() {
  const [page, setPage] = useState(1);
  const [actionFilter, setActionFilter] = useState("");
  const debouncedAction = useDebounce(actionFilter, 300);
  const [outcomeFilter, setOutcomeFilter] = useState("");
  const [selectedEvent, setSelectedEvent] = useState<AuditLogItem | null>(null);

  const auditQuery = useQuery({
    queryKey: ["audit-logs", page, debouncedAction, outcomeFilter],
    queryFn: () =>
      intentsApi.listAuditLogs({
        page,
        page_size: 20,
        action: debouncedAction || undefined,
        outcome: outcomeFilter || undefined,
      }),
  });

  const summary = auditQuery.data?.summary;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-[#243337]">
          Audit Trail
        </h1>
        <p className="mt-1 text-sm text-[#65736F]">
          Append-only record of intent planning, approvals, execution claims, recovery events, and
          exports.
        </p>
      </div>

      {/* Overview summary cards */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <SummaryMetric label="Total Events" value={summary?.total_events ?? 0} />
        <SummaryMetric
          label="Success"
          value={summary?.success_count ?? 0}
          tone="success"
        />
        <SummaryMetric
          label="Failures"
          value={summary?.failure_count ?? 0}
          tone="error"
        />
        <SummaryMetric
          label="Recovery Events"
          value={summary?.recovery_count ?? 0}
          tone="warning"
        />
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:max-w-2xl">
          <div className="relative">
            <Search
              className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[#65736F]"
              aria-hidden="true"
            />
            <Input
              value={actionFilter}
              onChange={(e) => {
                setActionFilter(e.target.value);
                setPage(1);
              }}
              aria-label="Filter audit events by action"
              placeholder="Filter by action (e.g. workflow.resumed)..."
              className="pl-9"
            />
          </div>

          <select
            aria-label="Filter audit events by outcome"
            value={outcomeFilter}
            onChange={(e) => {
              setOutcomeFilter(e.target.value);
              setPage(1);
            }}
            className="h-9 rounded-[8px] border border-[#DDE2DC] bg-white px-3 text-sm text-[#243337]"
          >
            <option value="">All outcomes</option>
            <option value="success">Success</option>
            <option value="warning">Warning / Recovery</option>
            <option value="failure">Failure</option>
            <option value="info">Info</option>
          </select>
        </div>
      </Card>

      {auditQuery.isLoading ? (
        <TableSkeleton rows={6} />
      ) : auditQuery.isError ? (
        <ErrorState
          message={auditQuery.error.message}
          onRetry={() => auditQuery.refetch()}
        />
      ) : !auditQuery.data || auditQuery.data.items.length === 0 ? (
        <EmptyState
          badge="APPLICATION AUDIT RECORDS"
          title="No audit events match the current filters"
          description="Plan, approve, or execute workflows to inspect persisted operational accountability events."
        />
      ) : (
        <Card className="overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-[#DDE2DC] bg-[#F5F4EF]/80 text-[11px] font-semibold uppercase tracking-wide text-[#65736F]">
                <tr>
                  <th className="px-4 py-3">Timestamp (UTC)</th>
                  <th className="px-4 py-3">Action</th>
                  <th className="px-4 py-3">Outcome</th>
                  <th className="px-4 py-3">Actor</th>
                  <th className="px-4 py-3">Resource</th>
                  <th className="px-4 py-3 text-right">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC] bg-white">
                {auditQuery.data.items.map((item) => (
                  <tr key={item.id} className="hover:bg-[#F5F4EF]/40">
                    <td className="whitespace-nowrap px-4 py-3 font-mono text-[11px] text-[#65736F]">
                      {formatUtcDateTime(item.created_at)}
                    </td>
                    <td className="px-4 py-3 font-mono text-xs font-medium text-[#243337]">
                      {item.action}
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={cn(
                          "inline-flex rounded-[6px] border px-2 py-0.5 font-mono text-[10px] font-medium uppercase",
                          item.outcome === "success"
                            ? "border-[#287451]/30 bg-[#287451]/10 text-[#287451]"
                            : item.outcome === "failure"
                              ? "border-[#B63E3E]/30 bg-[#B63E3E]/10 text-[#B63E3E]"
                              : item.outcome === "warning"
                                ? "border-[#9A681C]/30 bg-[#9A681C]/10 text-[#9A681C]"
                                : "border-[#326D91]/30 bg-[#326D91]/10 text-[#326D91]"
                        )}
                      >
                        {item.outcome}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-[#243337]">
                      {item.actor_email ?? item.actor_user_id ?? "system"}
                    </td>
                    <td className="px-4 py-3 font-mono text-[11px] text-[#65736F]">
                      {item.resource_type === "workflow_run" && item.resource_id ? (
                        <Link
                          href={`/workflows/${item.resource_id}`}
                          className="inline-flex items-center gap-1 text-[#173E43] hover:underline"
                        >
                          {item.resource_id.slice(0, 8)}...
                          <ArrowUpRight className="h-3 w-3" aria-hidden="true" />
                        </Link>
                      ) : (
                        <span>
                          {item.resource_type}
                          {item.resource_id ? `:${item.resource_id.slice(0, 8)}` : ""}
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => setSelectedEvent(item)}
                        className="font-mono text-[11px] font-medium text-[#173E43] hover:underline"
                      >
                        Inspect
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          <PaginationBar
            page={auditQuery.data.page}
            totalPages={Math.max(1, Math.ceil(auditQuery.data.total / auditQuery.data.page_size))}
            totalItems={auditQuery.data.total}
            onPageChange={setPage}
          />
        </Card>
      )}

      <Dialog
        open={Boolean(selectedEvent)}
        onClose={() => setSelectedEvent(null)}
        title={selectedEvent ? `Audit Event: ${selectedEvent.action}` : "Audit Event"}
      >
        {selectedEvent ? (
          <div className="space-y-3 text-xs text-[#243337]">
            <div className="grid grid-cols-2 gap-2 rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF]/70 p-3">
              <div>
                <p className="text-[10px] uppercase text-[#65736F]">Event ID</p>
                <p className="font-mono text-[11px]">{selectedEvent.id}</p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-[#65736F]">Timestamp</p>
                <p className="font-mono text-[11px]">
                  {formatUtcDateTime(selectedEvent.created_at)}
                </p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-[#65736F]">Actor</p>
                <p className="font-mono text-[11px]">
                  {selectedEvent.actor_email ?? selectedEvent.actor_user_id ?? "system"}
                </p>
              </div>
              <div>
                <p className="text-[10px] uppercase text-[#65736F]">Correlation ID</p>
                <p className="font-mono text-[11px]">
                  {selectedEvent.correlation_id ?? "—"}
                </p>
              </div>
            </div>

            <div>
              <p className="mb-1 text-[11px] font-semibold uppercase tracking-wide text-[#65736F]">
                Sanitized Technical Metadata
              </p>
              <pre className="max-h-72 overflow-auto rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF] p-3 font-mono text-[11px] text-[#243337]">
                {JSON.stringify(selectedEvent.metadata, null, 2)}
              </pre>
            </div>
          </div>
        ) : null}
      </Dialog>
    </div>
  );
}

function SummaryMetric({
  label,
  value,
  tone = "default",
}: {
  label: string;
  value: number;
  tone?: "default" | "success" | "error" | "warning";
}) {
  const toneClass =
    tone === "success"
      ? "text-[#287451]"
      : tone === "error"
        ? "text-[#B63E3E]"
        : tone === "warning"
          ? "text-[#9A681C]"
          : "text-[#243337]";
  return (
    <Card className="p-4">
      <p className="text-[11px] font-medium uppercase tracking-wide text-[#65736F]">{label}</p>
      <p className={cn("mt-1 font-mono text-xl font-semibold", toneClass)}>{value}</p>
    </Card>
  );
}
