"use client";

import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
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
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { IntentCommandBar } from "@/features/intents/intent-command-bar";
import { formatBps, formatCurrencyCents, formatShortDate, formatUtcDateTime } from "@/lib/format";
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
  });

  const trendsQuery = useQuery({
    queryKey: ["dashboard", "trends", dateRangeDays],
    queryFn: () => workspaceApi.getRevenueTrends(dateRangeDays),
  });

  const statusQuery = useQuery({
    queryKey: ["dashboard", "status", dateRangeDays],
    queryFn: () => workspaceApi.getStatusDistribution(dateRangeDays),
  });

  const alertsQuery = useQuery({
    queryKey: ["dashboard", "alerts", dateRangeDays],
    queryFn: () => workspaceApi.getOperationalAlerts(dateRangeDays),
  });

  const recentQuery = useQuery({
    queryKey: ["dashboard", "recent"],
    queryFn: () => workspaceApi.getRecentTransactions(8),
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
          <h1 className="font-heading text-2xl font-bold tracking-tight text-[#243337]">
            Operations Overview
          </h1>
          <p className="mt-1 text-sm text-[#65736F]">
            Live financial telemetry, transaction health, and gateway operations.
          </p>
        </div>

        <div
          role="group"
          aria-label="Date range filter"
          className="inline-flex rounded-[8px] border border-[#DDE2DC] bg-white p-1"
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
                  ? "bg-[#173E43] text-white"
                  : "text-[#65736F] hover:text-[#243337]"
              )}
            >
              {opt.label}
            </button>
          ))}
        </div>
      </div>

      {/* Integrated Intent Command Bar */}
      <IntentCommandBar />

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
              <p className="text-xs text-[#65736F]">Daily settled revenue (USD)</p>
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
              <div className="flex h-[260px] items-center justify-center text-sm text-[#65736F]">
                No revenue data recorded for this period.
              </div>
            ) : (
              <div className="h-[260px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={chartData} margin={{ top: 8, right: 12, left: 0, bottom: 0 }}>
                    <defs>
                      <linearGradient id="wayfoldRevFill" x1="0" y1="0" x2="0" y2="1">
                        <stop offset="5%" stopColor="#173E43" stopOpacity={0.22} />
                        <stop offset="95%" stopColor="#173E43" stopOpacity={0.01} />
                      </linearGradient>
                    </defs>
                    <CartesianGrid strokeDasharray="3 3" stroke="#DDE2DC" vertical={false} />
                    <XAxis
                      dataKey="date"
                      tick={{ fontSize: 11, fill: "#65736F" }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      tick={{ fontSize: 11, fill: "#65736F" }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `$${Number(v).toLocaleString()}`}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#FFFFFF",
                        borderColor: "#DDE2DC",
                        borderRadius: "8px",
                        fontSize: "12px",
                      }}
                      formatter={(val: number) => [`$${val.toLocaleString()}`, "Revenue"]}
                    />
                    <Area
                      type="linear"
                      dataKey="revenueDollars"
                      stroke="#173E43"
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
                <p className="text-xs text-[#B63E3E]">{statusQuery.error.message}</p>
              ) : (
                (statusQuery.data ?? []).map((item) => (
                  <div
                    key={item.status}
                    className="flex items-center justify-between rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF]/60 px-3 py-2"
                  >
                    <StatusBadge status={item.status} />
                    <div className="text-right">
                      <p className="font-mono text-xs font-semibold text-[#243337]">
                        {item.count.toLocaleString()}
                      </p>
                      <p className="font-mono text-[11px] text-[#65736F]">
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
                <p className="text-xs text-[#B63E3E]">{alertsQuery.error.message}</p>
              ) : (alertsQuery.data ?? []).length === 0 ? (
                <p className="text-xs text-[#65736F]">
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
                          ? "border-[#B63E3E]/35 bg-[#B63E3E]/10"
                          : "border-[#9A681C]/35 bg-[#9A681C]/10"
                      )}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-[#243337]">{alert.title}</span>
                        <span
                          className={cn(
                            "rounded-[4px] px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase text-white",
                            isCritical ? "bg-[#B63E3E]" : "bg-[#9A681C]"
                          )}
                        >
                          {alert.severity}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-[#243337]">{alert.description}</p>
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
            className="inline-flex items-center gap-1 text-xs font-medium text-[#173E43] hover:text-[#245359]"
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
            <table className="w-full border-collapse text-left text-sm">
              <thead>
                <tr className="border-b border-[#DDE2DC] bg-[#F5F4EF]/70 text-xs font-semibold uppercase tracking-wide text-[#65736F]">
                  <th className="px-5 py-3">Reference</th>
                  <th className="px-5 py-3">Customer</th>
                  <th className="px-5 py-3">Gateway</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Amount</th>
                  <th className="px-5 py-3 text-right">Occurred</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#DDE2DC]">
                {(recentQuery.data ?? []).map((tx) => (
                  <tr key={tx.id} className="hover:bg-[#F5F4EF]/60">
                    <td className="px-5 py-3 font-mono text-xs font-medium text-[#173E43]">
                      {tx.reference}
                    </td>
                    <td className="px-5 py-3 text-sm text-[#243337]">{tx.customer_name}</td>
                    <td className="px-5 py-3 text-xs text-[#65736F]">{tx.payment_gateway}</td>
                    <td className="px-5 py-3">
                      <StatusBadge status={tx.status} />
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-xs font-medium text-[#243337]">
                      {formatCurrencyCents(tx.amount_cents, tx.currency)}
                    </td>
                    <td className="px-5 py-3 text-right font-mono text-xs text-[#65736F]">
                      {formatUtcDateTime(tx.occurred_at)}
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
          <span className="text-xs font-medium text-[#65736F]">{title}</span>
          <Icon
            className={cn(
              "h-4 w-4",
              tone === "warning" ? "text-[#C36C48]" : "text-[#173E43]"
            )}
            aria-hidden="true"
          />
        </div>
        {loading ? (
          <Skeleton className="mt-3 h-7 w-28" />
        ) : (
          <p className="mt-2 font-heading text-2xl font-bold tracking-tight text-[#243337]">
            {value ?? "—"}
          </p>
        )}
        {subtitle ? (
          <p className="mt-1 text-xs text-[#65736F]">{subtitle}</p>
        ) : null}
      </CardContent>
    </Card>
  );
}
