"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FilePlus2, Lock } from "lucide-react";
import { useState } from "react";

import { ErrorState, TableSkeleton } from "@/components/shared/state-views";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Skeleton } from "@/components/ui/skeleton";
import { formatBps, formatCurrencyCents, formatIstDateTime } from "@/lib/format";
import { QUERY_STALE_TIMES } from "@/lib/query-policies";
import { dateRangeParams, workspaceApi } from "@/services/workspace";

export function ReportsView() {
  const queryClient = useQueryClient();
  const [days, setDays] = useState<7 | 30 | 90>(30);
  const [reportTitle, setReportTitle] = useState("Operations Revenue Snapshot");
  const [reportType, setReportType] = useState<
    "revenue_summary" | "transaction_ledger" | "gateway_health"
  >("revenue_summary");
  const [exportError, setExportError] = useState<string | null>(null);

  const meQuery = useQuery({
    queryKey: ["auth", "me"],
    queryFn: workspaceApi.getMe,
    staleTime: QUERY_STALE_TIMES.authMe,
  });

  const summaryQuery = useQuery({
    queryKey: ["reports", "summary", days],
    queryFn: () => workspaceApi.getReportSummary(days),
    staleTime: QUERY_STALE_TIMES.reports,
  });

  const listQuery = useQuery({
    queryKey: ["reports", "list"],
    queryFn: workspaceApi.listReports,
    staleTime: QUERY_STALE_TIMES.reports,
  });

  const canMutateOrExport =
    meQuery.data?.role === "ADMIN" ||
    meQuery.data?.role === "OPERATOR" ||
    meQuery.data?.role === "ANALYST";

  const createMutation = useMutation({
    mutationFn: () => {
      const range = dateRangeParams(days);
      return workspaceApi.generateReport({
        title: reportTitle,
        report_type: reportType,
        ...range,
      });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["reports", "list"] });
      queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
    },
  });

  async function handleExportCsv() {
    setExportError(null);
    try {
      const blob = await workspaceApi.exportReportsCsv(days);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `wayfold-transactions-${days}d.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setExportError(err instanceof Error ? err.message : "CSV export failed");
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)]">
            Reports & Analytics
          </h1>
          <p className="mt-1 text-sm text-[var(--wf-text-muted)]">
            Gateway performance, net settlement summaries, and permission-guarded CSV exports.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <select
            aria-label="Report period"
            value={days}
            onChange={(e) => setDays(Number(e.target.value) as 7 | 30 | 90)}
            className="h-9 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 text-sm text-[var(--wf-text)]"
          >
            <option value={7}>Last 7 days</option>
            <option value={30}>Last 30 days</option>
            <option value={90}>Last 90 days</option>
          </select>

          <Button
            variant="secondary"
            disabled={!canMutateOrExport}
            onClick={handleExportCsv}
            title={
              canMutateOrExport
                ? "Download sanitized CSV ledger"
                : "Requires ANALYST, OPERATOR, or ADMIN role"
            }
          >
            {canMutateOrExport ? (
              <Download className="h-4 w-4" />
            ) : (
              <Lock className="h-4 w-4" />
            )}
            Export CSV
          </Button>
        </div>
      </div>

      {exportError ? <ErrorState title="Export failed" message={exportError} /> : null}

      {summaryQuery.isError ? (
        <ErrorState
          message={summaryQuery.error.message}
          onRetry={() => summaryQuery.refetch()}
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          <SummaryCard
            label="Gross Revenue"
            value={
              summaryQuery.data
                ? formatCurrencyCents(summaryQuery.data.total_revenue_cents)
                : undefined
            }
            loading={summaryQuery.isLoading}
          />
          <SummaryCard
            label="Refunded"
            value={
              summaryQuery.data
                ? formatCurrencyCents(summaryQuery.data.refunded_cents)
                : undefined
            }
            loading={summaryQuery.isLoading}
          />
          <SummaryCard
            label="Net Revenue"
            value={
              summaryQuery.data
                ? formatCurrencyCents(summaryQuery.data.net_revenue_cents)
                : undefined
            }
            loading={summaryQuery.isLoading}
          />
          <SummaryCard
            label="Success Rate"
            value={
              summaryQuery.data ? formatBps(summaryQuery.data.success_rate_bps) : undefined
            }
            loading={summaryQuery.isLoading}
          />
        </div>
      )}

      {/* Gateway Breakdown & Report Generation */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Gateway Performance Breakdown</CardTitle>
          </CardHeader>
          {summaryQuery.isLoading ? (
            <TableSkeleton rows={4} />
          ) : (
            <div className="overflow-x-auto">
              <table className="wf-table w-full border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)]/70 text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                    <th className="px-5 py-3">Gateway</th>
                    <th className="px-5 py-3 text-right">Total</th>
                    <th className="px-5 py-3 text-right">Succeeded</th>
                    <th className="px-5 py-3 text-right">Failed</th>
                    <th className="px-5 py-3 text-right">Settled Revenue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--wf-border)]">
                  {(summaryQuery.data?.by_gateway ?? []).map((gw) => (
                    <tr key={gw.payment_gateway}>
                      <td className="px-5 py-3 font-medium text-[var(--wf-text)]">
                        {gw.payment_gateway}
                      </td>
                      <td className="px-5 py-3 text-right font-mono text-xs">
                        {gw.total_transactions.toLocaleString()}
                      </td>
                      <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-success)]">
                        {gw.succeeded_transactions.toLocaleString()}
                      </td>
                      <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-error)]">
                        {gw.failed_transactions.toLocaleString()}
                      </td>
                      <td className="px-5 py-3 text-right font-mono text-xs font-semibold">
                        {formatCurrencyCents(gw.revenue_cents)}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Save Report Snapshot</CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div>
              <label
                htmlFor="report-title"
                className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]"
              >
                Report Title
              </label>
              <Input
                id="report-title"
                value={reportTitle}
                onChange={(e) => setReportTitle(e.target.value)}
                disabled={!canMutateOrExport}
              />
            </div>

            <div>
              <label
                htmlFor="report-type"
                className="mb-1 block text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]"
              >
                Report Type
              </label>
              <select
                id="report-type"
                value={reportType}
                onChange={(e) =>
                  setReportType(
                    e.target.value as "revenue_summary" | "transaction_ledger" | "gateway_health"
                  )
                }
                disabled={!canMutateOrExport}
                className="h-9 w-full rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 text-sm text-[var(--wf-text)]"
              >
                <option value="revenue_summary">Revenue Summary</option>
                <option value="transaction_ledger">Transaction Ledger</option>
                <option value="gateway_health">Gateway Health</option>
              </select>
            </div>

            {!canMutateOrExport ? (
              <p className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] p-2.5 text-xs text-[var(--wf-text-muted)]">
                Your role (<span className="font-mono">{meQuery.data?.role ?? "VIEWER"}</span>)
                is read-only. Report generation requires ANALYST, OPERATOR, or ADMIN.
              </p>
            ) : null}

            {createMutation.isError ? (
              <p className="text-xs text-[var(--wf-error)]">{createMutation.error.message}</p>
            ) : null}

            <Button
              variant="primary"
              className="w-full"
              disabled={!canMutateOrExport || createMutation.isPending || reportTitle.trim().length < 3}
              onClick={() => createMutation.mutate()}
            >
              <FilePlus2 className="h-4 w-4" />
              {createMutation.isPending ? "Saving Snapshot..." : "Generate Snapshot"}
            </Button>
          </CardContent>
        </Card>
      </div>

      {/* Saved Reports */}
      <Card>
        <CardHeader>
          <CardTitle>Saved Report Snapshots</CardTitle>
        </CardHeader>
        {listQuery.isLoading ? (
          <TableSkeleton rows={3} />
        ) : (listQuery.data ?? []).length === 0 ? (
          <CardContent className="py-8 text-center text-sm text-[var(--wf-text-muted)]">
            No report snapshots saved yet.
          </CardContent>
        ) : (
          <div className="divide-y divide-[var(--wf-border)]">
            {listQuery.data!.map((rep) => (
              <div
                key={rep.id}
                className="flex flex-wrap items-center justify-between gap-2 px-5 py-3 text-sm"
              >
                <div>
                  <p className="font-medium text-[var(--wf-text)]">{rep.title}</p>
                  <p className="font-mono text-xs text-[var(--wf-text-muted)]">
                    {rep.report_type} • Created {formatIstDateTime(rep.created_at)}
                  </p>
                </div>
                <span className="font-mono text-xs font-semibold text-[var(--wf-primary)]">
                  {formatCurrencyCents(Number(rep.summary_json.net_revenue_cents ?? 0))}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}

function SummaryCard({
  label,
  value,
  loading,
}: {
  label: string;
  value?: string;
  loading?: boolean;
}) {
  return (
    <Card>
      <CardContent className="p-4">
        <p className="text-xs font-medium text-[var(--wf-text-muted)]">{label}</p>
        {loading ? (
          <Skeleton className="mt-2 h-7 w-24" />
        ) : (
          <p className="mt-2 font-heading text-xl font-bold text-[var(--wf-text)]">{value ?? "—"}</p>
        )}
      </CardContent>
    </Card>
  );
}
