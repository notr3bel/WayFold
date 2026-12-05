"use client";

import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  Command,
  DollarSign,
  Layers,
  TrendingUp,
  Users,
} from "lucide-react";
import Link from "next/link";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { ErrorState, TableSkeleton } from "@/components/shared/state-views";
import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatBps, formatCurrencyCents, formatIstDateTime, formatShortDate } from "@/lib/format";
import { QUERY_STALE_TIMES } from "@/lib/query-policies";
import { cn } from "@/lib/utils";
import { workspaceApi } from "@/services/workspace";
import { useUiStore } from "@/stores/ui-store";

const DATE_OPTIONS: Array<{ label: string; value: 7 | 30 | 90 }> = [
  { label: "Last 7 days", value: 7 },
  { label: "Last 30 days", value: 30 },
  { label: "Last 90 days", value: 90 },
];

export function OverviewView() {
  const { dateRangeDays, setDateRangeDays } = useUiStore();

  const summaryQuery = useQuery({
    queryKey: ["dashboard", "summary", dateRangeDays],
    queryFn: () => workspaceApi.getDashboardSummary(dateRangeDays),
    staleTime: QUERY_STALE_TIMES.dashboardSummary,
  });

  const trendsQuery = useQuery({
    queryKey: ["dashboard", "trends", dateRangeDays],
    queryFn: () => workspaceApi.getRevenueTrends(dateRangeDays),
    staleTime: QUERY_STALE_TIMES.dashboardSummary,
  });

  const statusQuery = useQuery({
    queryKey: ["dashboard", "status", dateRangeDays],
    queryFn: () => workspaceApi.getStatusDistribution(dateRangeDays),
    staleTime: QUERY_STALE_TIMES.dashboardSummary,
  });

  const alertsQuery = useQuery({
    queryKey: ["dashboard", "alerts", dateRangeDays],
    queryFn: () => workspaceApi.getOperationalAlerts(dateRangeDays),
    staleTime: QUERY_STALE_TIMES.dashboardAlerts,
  });

  const recentQuery = useQuery({
    queryKey: ["dashboard", "recent"],
    queryFn: () => workspaceApi.getRecentTransactions(8),
    staleTime: QUERY_STALE_TIMES.transactions,
  });

  const chartData = (trendsQuery.data ?? []).map((pt) => ({
    date: formatShortDate(pt.bucket_date),
    revenueDollars: Math.round(pt.revenue_cents / 100),
    revenueCents: pt.revenue_cents,
    transactions: pt.transaction_count,
    failed: pt.failed_count,
  }));

  return (
    <div className="space-y-6">
      {/* Header + Date Range Filter */}
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)]">
            Operations Overview
          </h1>
          <p className="mt-1 text-sm text-[var(--wf-text-muted)]">
            Live financial telemetry, transaction health, and gateway operations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div
            role="group"
            aria-label="Date range filter"
            className="inline-flex rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-1"
          >
            {DATE_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setDateRangeDays(opt.value)}
                aria-pressed={dateRangeDays === opt.value}
                className={cn(
                  "rounded-[6px] px-3 py-1.5 text-xs font-medium transition-colors",
                  dateRangeDays === opt.value
                    ? "bg-[var(--wf-primary)] text-[var(--wf-text-inverse)]"
                    : "text-[var(--wf-text-muted)] hover:text-[var(--wf-text)]"
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <Link href="/intent">
            <Button variant="primary" size="sm" className="h-9 gap-1.5">
              <Command className="h-3.5 w-3.5" aria-hidden="true" />
              <span>Open Intent Canvas</span>
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      {summaryQuery.isError ? (
        <ErrorState
          title="Could not load dashboard metrics"
          message={summaryQuery.error.message}
          onRetry={() => summaryQuery.refetch()}
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-5">
          <KpiCard
            title="Total Revenue"
            value={
              summaryQuery.data
                ? formatCurrencyCents(
                    summaryQuery.data.total_revenue_cents,
                    summaryQuery.data.currency
                  )
                : undefined
            }
            subtitle="Succeeded settlements"
            icon={DollarSign}
            loading={summaryQuery.isLoading}
          />
          <KpiCard
            title="Total Transactions"
            value={summaryQuery.data?.total_transactions.toLocaleString()}
            subtitle={`${dateRangeDays}-day volume`}
            icon={Layers}
            loading={summaryQuery.isLoading}
          />
          <KpiCard
            title="Success Rate"
            value={
              summaryQuery.data ? formatBps(summaryQuery.data.success_rate_bps) : undefined
            }
            subtitle={
              summaryQuery.data
                ? `${summaryQuery.data.succeeded_transactions.toLocaleString()} succeeded`
                : undefined
            }
            icon={TrendingUp}
            loading={summaryQuery.isLoading}
          />
          <KpiCard
            title="Failed Transactions"
            value={summaryQuery.data?.failed_transactions.toLocaleString()}
            subtitle="Requires operational review"
            icon={AlertTriangle}
            tone="warning"
            loading={summaryQuery.isLoading}
          />
          <KpiCard
            title="Active Customers"
            value={summaryQuery.data?.active_customers.toLocaleString()}
            subtitle="Distinct transacting accounts"
            icon={Users}
            loading={summaryQuery.isLoading}
          />
        </div>
      )}

      {/* Charts + Alerts Row */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        {/* Revenue Trends */}
        <Card className="xl:col-span-2">
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Revenue Trend</CardTitle>
              <p className="text-xs text-[var(--wf-text-muted)]">Daily settled revenue (USD)</p>
            </div>
          </CardHeader>
          <CardContent>
            {trendsQuery.isLoading ? (
              <Skeleton className="h-[260px] w-full" />
            ) : trendsQuery.isError ? (
              <ErrorState
                message={trendsQuery.error.message}
                onRetry={() => trendsQuery.refetch()}
              />
            ) : chartData.length === 0 ? (
              <div className="flex h-[260px] items-center justify-center text-sm text-[var(--wf-text-muted)]">
                No revenue data recorded for this period.
              </div>
            ) : (
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="wayfoldRevFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="var(--wf-chart-1)" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="var(--wf-chart-1)" stopOpacity={0.01} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--wf-chart-grid)" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 11, fill: "var(--wf-chart-axis)" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: "var(--wf-chart-axis)" }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `$${Number(v).toLocaleString()}`}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--wf-chart-tooltip-bg)",
                        borderColor: "var(--wf-chart-tooltip-border)",
                        borderRadius: "8px",
                        fontSize: "12px",
                      }}
                      formatter={(val: number) => [`$${val.toLocaleString()}`, "Revenue"]}
                    />
                    <Area
                      type="linear"
                      dataKey="revenueDollars"
                      stroke="var(--wf-chart-1)"
                      strokeWidth={2}
                      fill="url(#wayfoldRevFill)"
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Status Distribution & Alerts */}
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Status Distribution</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {statusQuery.isLoading ? (
                <Skeleton className="h-32 w-full" />
              ) : statusQuery.isError ? (
                <p className="text-xs text-[var(--wf-error)]">{statusQuery.error.message}</p>
              ) : (
                (statusQuery.data ?? []).map((item) => (
                  <div
                    key={item.status}
                    className="flex items-center justify-between rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 px-3 py-2"
                  >
                    <StatusBadge status={item.status} />
                    <div className="text-right">
                      <p className="font-mono text-xs font-semibold text-[var(--wf-text)]">
                        {item.count.toLocaleString()}
                      </p>
                      <p className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                        {formatCurrencyCents(item.amount_cents)}
                      </p>
                    </div>
                  </div>
                ))
              )}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Operational Alerts</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5">
              {alertsQuery.isLoading ? (
                <Skeleton className="h-20 w-full" />
              ) : alertsQuery.isError ? (
                <p className="text-xs text-[var(--wf-error)]">{alertsQuery.error.message}</p>
              ) : (alertsQuery.data ?? []).length === 0 ? (
                <p className="text-xs text-[var(--wf-text-muted)]">
                  All payment gateways operating within normal thresholds.
                </p>
              ) : (
                (alertsQuery.data ?? []).map((alert) => {
                  const isCritical = alert.severity === "critical";
                  return (
                    <div
                      key={alert.id}
                      className={cn(
                        "rounded-[8px] border p-3",
                        isCritical
                          ? "border-[var(--wf-error)]/35 bg-[var(--wf-error)]/10"
                          : "border-[var(--wf-warning)]/35 bg-[var(--wf-warning)]/10"
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[var(--wf-text)]">{alert.title}</span>
                        <span
                          className={cn(
                            "rounded-[4px] px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase text-white",
                            isCritical ? "bg-[var(--wf-error)]" : "bg-[var(--wf-warning)]"
                          )}
                        >
                          {alert.severity}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-[var(--wf-text)]">{alert.description}</p>
                    </div>
                  );
                })
              )}
            </CardContent>
          </Card>
        </div>
      </div>

      {/* Recent Transactions */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <CardTitle>Recent Transactions</CardTitle>
          <Link
            href="/transactions"
            className="inline-flex items-center gap-1 text-xs font-medium text-[var(--wf-primary)] hover:text-[#245359]"
          >
            View all transactions
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </CardHeader>
        {recentQuery.isLoading ? (
          <TableSkeleton rows={5} />
        ) : recentQuery.isError ? (
          <div className="p-5">
            <ErrorState
              message={recentQuery.error.message}
              onRetry={() => recentQuery.refetch()}
            />
          </div>
        ) : (
          <div className="overflow-x-auto" tabIndex={0} aria-label="Recent transactions table">
            <table className="wf-table w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[var(--wf-border)] bg-[var(--wf-bg)]/70 text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                  <th className="px-5 py-3">Reference</th>
                  <th className="px-5 py-3">Customer</th>
                  <th className="px-5 py-3">Gateway</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Amount</th>
                  <th className="px-5 py-3 text-right">Occurred</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[var(--wf-border)]">
                {(recentQuery.data ?? []).map((tx) => (
                  <tr key={tx.id} className="hover:bg-[var(--wf-hover)]/60">
                    <td className="px-5 py-3 font-mono text-xs font-medium text-[var(--wf-primary)]">
                      {tx.reference}
                    </td>
                    <td className="px-5 py-3 text-sm text-[var(--wf-text)]">{tx.customer_name}</td>
                    <td className="px-5 py-3 text-xs text-[var(--wf-text-muted)]">{tx.payment_gateway}</td>
                    <td className="px-5 py-3">
                      <StatusBadge status={tx.status} />
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-xs font-medium text-[var(--wf-text)]">
                      {formatCurrencyCents(tx.amount_cents, tx.currency)}
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-xs text-[var(--wf-text-muted)]">
                      {formatIstDateTime(tx.occurred_at)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  );
}

function KpiCard({
  title,
  value,
  subtitle,
  icon: Icon,
  loading,
  tone = "default",
}: {
  title: string;
  value?: string;
  subtitle?: string;
  icon: typeof DollarSign;
  loading?: boolean;
  tone?: "default" | "warning";
}) {
  return (
    <Card>
      <CardContent className="p-4">
        <div className="flex items-center justify-between">
          <span className="text-xs font-medium text-[var(--wf-text-muted)]">{title}</span>
          <Icon
            className={cn(
              "h-4 w-4",
              tone === "warning" ? "text-[var(--wf-accent)]" : "text-[var(--wf-primary)]"
            )}
            aria-hidden="true"
          />
        </div>
        {loading ? (
          <Skeleton className="mt-3 h-7 w-28" />
        ) : (
          <p className="mt-2 font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)]">
            {value ?? "—"}
          </p>
        )}
        {subtitle ? (
          <p className="mt-1 text-xs text-[var(--wf-text-muted)]">{subtitle}</p>
        ) : null}
      </CardContent>
    </Card>
  );
}
