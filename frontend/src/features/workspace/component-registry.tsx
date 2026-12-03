"use client";

import {
  AlertTriangle,
  CheckCircle2,
  CreditCard,
  FileDown,
  Package,
  ShieldCheck,
  TrendingUp,
  Users,
} from "lucide-react";
import type { ComponentType, ReactNode } from "react";
import { useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatCurrencyCents, formatUtcDateTime } from "@/lib/format";
import { API_BASE, getAccessToken } from "@/services/api-client";
import type { WorkspaceSectionSpec } from "@/types/intent";

export interface WorkspaceSectionRenderProps {
  section: WorkspaceSectionSpec;
  artifact: Record<string, unknown> | undefined;
}

export type WorkspaceComponentRenderer = ComponentType<WorkspaceSectionRenderProps>;

function formatCompactCurrencyAxis(dollars: number): string {
  if (Math.abs(dollars) >= 1_000_000) {
    return `$${(dollars / 1_000_000).toFixed(1)}M`;
  }
  if (Math.abs(dollars) >= 1_000) {
    return `$${(dollars / 1_000).toFixed(1)}k`;
  }
  return `$${dollars.toFixed(0)}`;
}

function SafeEmptyState({ title, message }: { title: string; message: string }) {
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{title}</CardTitle>
      </CardHeader>
      <CardContent>
        <p className="text-xs text-[var(--wf-text-muted)]">{message}</p>
      </CardContent>
    </Card>
  );
}

function FailureInvestigationFindingsCard({ section, artifact }: WorkspaceSectionRenderProps) {
  if (!artifact) {
    return (
      <SafeEmptyState
        title={section.title}
        message={section.empty_state_message ?? "Failure analysis data is unavailable."}
      />
    );
  }
  const totalTx = Number(artifact.total_transactions_in_scope ?? 0);
  const failedTx = Number(artifact.failed_transaction_count ?? 0);
  const rateBps = Number(artifact.failure_rate_bps ?? 0);
  const affectedCust = Number(artifact.affected_customer_count ?? 0);
  const affectedAmt = Number(artifact.affected_amount_cents ?? 0);
  const facts = (artifact.observed_facts as string[] | undefined) ?? [];
  const findings = (artifact.inferred_findings as string[] | undefined) ?? [];
  const confidence = String(artifact.confidence_level ?? "medium");

  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center justify-between gap-2 pb-3">
        <div className="flex items-center gap-2">
          <AlertTriangle className="h-4 w-4 text-[var(--wf-accent)]" aria-hidden="true" />
          <CardTitle className="text-base">{section.title}</CardTitle>
        </div>
        <span className="rounded-[6px] border border-[var(--wf-primary)]/20 bg-[var(--wf-selected)] px-2 py-0.5 font-mono text-[10px] font-medium uppercase text-[var(--wf-primary)]">
          {confidence} confidence
        </span>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <MetricTile label="Failed Transactions" value={`${failedTx} / ${totalTx}`} />
          <MetricTile
            label="Observed Failure Rate"
            value={totalTx > 0 ? `${(rateBps / 100).toFixed(2)}%` : "0.00%"}
          />
          <MetricTile label="Affected Customers" value={String(affectedCust)} />
          <MetricTile label="Impacted Value" value={formatCurrencyCents(affectedAmt)} />
        </div>

        {facts.length > 0 ? (
          <div className="space-y-1.5">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
              Observed Facts (Verified Database Aggregates)
            </p>
            <ul className="list-disc space-y-1 pl-4 text-xs text-[var(--wf-text)]">
              {facts.map((fact, idx) => (
                <li key={idx}>{fact}</li>
              ))}
            </ul>
          </div>
        ) : null}

        {findings.length > 0 ? (
          <div className="rounded-[8px] border border-[var(--wf-primary)]/20 bg-[var(--wf-selected)]/60 p-3 text-xs text-[var(--wf-primary)]">
            <p className="font-semibold">
              Likely Contributing Factor Based on Recorded Transaction Events
            </p>
            <p className="mt-1">{findings.join(" ")}</p>
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function FailureReasonDistributionCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const reasons = (artifact?.top_failure_reasons as Array<Record<string, unknown>> | undefined) ?? [];
  if (!artifact || reasons.length === 0) {
    return (
      <SafeEmptyState
        title={section.title}
        message="No failure reasons recorded in the selected time window."
      />
    );
  }
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{section.title}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto" tabIndex={0} aria-label={section.title}>
          <table className="wf-table w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--wf-border)] text-[10px] uppercase text-[var(--wf-text-muted)]">
                <th className="py-1.5 pr-3">Code</th>
                <th className="py-1.5 pr-3">Reason</th>
                <th className="py-1.5 pr-3 text-right">Count</th>
                <th className="py-1.5 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--wf-border)]">
              {reasons.map((r, idx) => (
                <tr key={`${String(r.failure_code)}-${idx}`}>
                  <td className="py-2 pr-3 font-mono font-medium text-[var(--wf-text)]">
                    {String(r.failure_code)}
                  </td>
                  <td className="py-2 pr-3 text-[var(--wf-text-muted)]">{String(r.failure_reason)}</td>
                  <td className="py-2 pr-3 text-right font-mono">{String(r.count)}</td>
                  <td className="py-2 text-right font-mono">
                    {formatCurrencyCents(Number(r.amount_cents ?? 0))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function EvidencePanelCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const events = (artifact?.supporting_events as Array<Record<string, unknown>> | undefined) ?? [];
  if (!artifact || events.length === 0) {
    return (
      <SafeEmptyState title={section.title} message="No supporting gateway events recorded." />
    );
  }
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{section.title}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="divide-y divide-[var(--wf-border)]">
          {events.slice(0, 8).map((ev, idx) => (
            <div key={`${String(ev.transaction_reference)}-${idx}`} className="py-2 text-xs">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="font-mono font-medium text-[var(--wf-text)]">
                  {String(ev.transaction_reference)} • {String(ev.payment_gateway)}
                </span>
                <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">
                  {formatUtcDateTime(String(ev.occurred_at ?? ""))}
                </span>
              </div>
              <p className="mt-0.5 text-[var(--wf-text-muted)]">
                [{String(ev.event_type)}] {String(ev.message)}
              </p>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function GatewayComparisonCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const gateways = (artifact?.gateways as Array<Record<string, unknown>> | undefined) ?? [];
  if (!artifact || gateways.length === 0) {
    return (
      <SafeEmptyState title={section.title} message="No gateway transaction data available." />
    );
  }

  const chartData = gateways.map((g) => ({
    gateway: String(g.payment_gateway),
    successPct: Number((Number(g.success_rate_bps ?? 0) / 100).toFixed(1)),
    failurePct: Number((Number(g.failure_rate_bps ?? 0) / 100).toFixed(1)),
  }));

  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center gap-2 pb-2">
        <CreditCard className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
        <CardTitle className="text-sm">{section.title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="h-52 w-full" aria-label="Gateway success rate bar chart">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--wf-chart-grid)" />
              <XAxis dataKey="gateway" tick={{ fontSize: 11, fill: "var(--wf-chart-axis)" }} />
              <YAxis unit="%" tick={{ fontSize: 11, fill: "var(--wf-chart-axis)" }} domain={[0, 100]} />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--wf-chart-tooltip-bg)",
                  borderColor: "var(--wf-chart-tooltip-border)",
                  color: "var(--wf-text)",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
              />
              <Bar dataKey="successPct" name="Success %" fill="var(--wf-chart-1)" radius={[4, 4, 0, 0]} />
              <Bar dataKey="failurePct" name="Failure %" fill="var(--wf-chart-3)" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
        <div className="overflow-x-auto" tabIndex={0} aria-label={section.title}>
          <table className="wf-table w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--wf-border)] text-[10px] uppercase text-[var(--wf-text-muted)]">
                <th className="py-1.5 pr-3">Gateway</th>
                <th className="py-1.5 pr-3 text-right">Total</th>
                <th className="py-1.5 pr-3 text-right">Succeeded</th>
                <th className="py-1.5 pr-3 text-right">Failed</th>
                <th className="py-1.5 pr-3 text-right">Success Rate</th>
                <th className="py-1.5 text-right">Succeeded Volume</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--wf-border)]">
              {gateways.map((g) => (
                <tr key={String(g.payment_gateway)}>
                  <td className="py-2 pr-3 font-medium text-[var(--wf-text)]">
                    {String(g.payment_gateway)}
                  </td>
                  <td className="py-2 pr-3 text-right font-mono">{String(g.total_transactions)}</td>
                  <td className="py-2 pr-3 text-right font-mono">
                    {String(g.succeeded_transactions)}
                  </td>
                  <td className="py-2 pr-3 text-right font-mono text-[var(--wf-error)]">
                    {String(g.failed_transactions)}
                  </td>
                  <td className="py-2 pr-3 text-right font-mono">
                    {(Number(g.success_rate_bps ?? 0) / 100).toFixed(2)}%
                  </td>
                  <td className="py-2 text-right font-mono">
                    {formatCurrencyCents(Number(g.succeeded_volume_cents ?? 0))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function AffectedCustomersCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const customers = (artifact?.customers as Array<Record<string, unknown>> | undefined) ?? [];
  if (!artifact || customers.length === 0) {
    return (
      <SafeEmptyState
        title={section.title}
        message={section.empty_state_message ?? "No affected customers in this scope."}
      />
    );
  }
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center justify-between gap-2 pb-2">
        <div className="flex items-center gap-2">
          <Users className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
          <CardTitle className="text-sm">{section.title}</CardTitle>
        </div>
        <span className="font-mono text-xs text-[var(--wf-text-muted)]">
          {String(artifact.total_affected_customers)} customer(s) •{" "}
          {formatCurrencyCents(Number(artifact.total_affected_amount_cents ?? 0))}
        </span>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto" tabIndex={0} aria-label={section.title}>
          <table className="wf-table w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--wf-border)] text-[10px] uppercase text-[var(--wf-text-muted)]">
                <th className="py-1.5 pr-3">Customer</th>
                <th className="py-1.5 pr-3">Company</th>
                <th className="py-1.5 pr-3">Segment</th>
                <th className="py-1.5 pr-3 text-right">Failed Tx</th>
                <th className="py-1.5 text-right">Affected Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--wf-border)]">
              {customers.map((c) => (
                <tr key={String(c.customer_id)}>
                  <td className="py-2 pr-3 font-medium text-[var(--wf-text)]">{String(c.customer_name)}</td>
                  <td className="py-2 pr-3 text-[var(--wf-text-muted)]">{String(c.company ?? "—")}</td>
                  <td className="py-2 pr-3 font-mono uppercase text-[var(--wf-text-muted)]">
                    {String(c.segment)}
                  </td>
                  <td className="py-2 pr-3 text-right font-mono">
                    {String(c.failed_transaction_count)}
                  </td>
                  <td className="py-2 text-right font-mono">
                    {formatCurrencyCents(Number(c.affected_amount_cents ?? 0))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function TransactionsTableCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const records = (artifact?.records as Array<Record<string, unknown>> | undefined) ?? [];
  if (!artifact || records.length === 0) {
    return (
      <SafeEmptyState
        title={section.title}
        message={section.empty_state_message ?? "No transactions matched the requested filters."}
      />
    );
  }
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center justify-between gap-2 pb-2">
        <CardTitle className="text-sm">{section.title}</CardTitle>
        <span className="font-mono text-xs text-[var(--wf-text-muted)]">
          {String(artifact.returned_count ?? records.length)} shown of{" "}
          {String(artifact.total_matching ?? records.length)} matching
        </span>
      </CardHeader>
      <CardContent>
        <div className="overflow-x-auto" tabIndex={0} aria-label={section.title}>
          <table className="wf-table w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--wf-border)] text-[10px] uppercase text-[var(--wf-text-muted)]">
                <th className="py-1.5 pr-3">Reference</th>
                <th className="py-1.5 pr-3">Customer</th>
                <th className="py-1.5 pr-3">Gateway</th>
                <th className="py-1.5 pr-3">Status</th>
                <th className="py-1.5 pr-3">Occurred</th>
                <th className="py-1.5 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--wf-border)]">
              {records.map((r) => (
                <tr key={String(r.id)}>
                  <td className="py-2 pr-3 font-mono font-medium text-[var(--wf-text)]">
                    {String(r.reference)}
                  </td>
                  <td className="py-2 pr-3 text-[var(--wf-text)]">{String(r.customer_name)}</td>
                  <td className="py-2 pr-3 text-[var(--wf-text-muted)]">{String(r.payment_gateway)}</td>
                  <td className="py-2 pr-3 font-mono uppercase">{String(r.status)}</td>
                  <td className="py-2 pr-3 font-mono text-[var(--wf-text-muted)]">
                    {formatUtcDateTime(String(r.occurred_at ?? ""))}
                  </td>
                  <td className="py-2 text-right font-mono font-medium text-[var(--wf-text)]">
                    {formatCurrencyCents(Number(r.amount_cents ?? 0))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function ProductRankingCardsCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const items = (artifact?.items as Array<Record<string, unknown>> | undefined) ?? [];
  if (!artifact || items.length === 0) {
    return <SafeEmptyState title={section.title} message="No ranked products found." />;
  }
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center gap-2 pb-2">
        <Package className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
        <CardTitle className="text-sm">{section.title}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          {items.slice(0, 6).map((item) => (
            <div
              key={String(item.product_id)}
              className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/70 p-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-xs font-semibold text-[var(--wf-accent)]">
                  #{String(item.rank)}
                </span>
                <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">{String(item.sku)}</span>
              </div>
              <p className="mt-1 font-heading text-sm font-semibold text-[var(--wf-text)]">
                {String(item.name)}
              </p>
              <p className="mt-2 font-mono text-sm font-semibold text-[var(--wf-primary)]">
                {formatCurrencyCents(Number(item.revenue_cents ?? 0))}
              </p>
              <p className="mt-0.5 font-mono text-[11px] text-[var(--wf-text-muted)]">
                {String(item.units_sold)} units •{" "}
                {(Number(item.revenue_share_bps ?? 0) / 100).toFixed(1)}% share
              </p>
            </div>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}

function ProductComparisonChartCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const products = (artifact?.products as Array<Record<string, unknown>> | undefined) ?? [];
  if (!artifact || products.length === 0) {
    return <SafeEmptyState title={section.title} message="No product comparison data." />;
  }
  const data = products.map((p) => ({
    name: String(p.name).slice(0, 18),
    revenueDollars: Number((Number(p.revenue_cents ?? 0) / 100).toFixed(2)),
    units: Number(p.units_sold ?? 0),
  }));
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{section.title} ($)</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="h-56 w-full" aria-label="Product revenue comparison chart">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--wf-chart-grid)" />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: "var(--wf-chart-axis)" }} />
              <YAxis
                tick={{ fontSize: 11, fill: "var(--wf-chart-axis)" }}
                tickFormatter={(v) => formatCompactCurrencyAxis(Number(v))}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--wf-chart-tooltip-bg)",
                  borderColor: "var(--wf-chart-tooltip-border)",
                  color: "var(--wf-text)",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
                formatter={(value) => [
                  formatCurrencyCents(Math.round(Number(value ?? 0) * 100)),
                  "Revenue",
                ]}
              />
              <Bar dataKey="revenueDollars" name="Revenue" fill="var(--wf-chart-1)" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

function ProductComparisonTableCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const products = (artifact?.products as Array<Record<string, unknown>> | undefined) ?? [];
  const partialWarning =
    typeof artifact?.partial_set_warning === "string" ? artifact.partial_set_warning : null;
  if (!artifact || products.length === 0) {
    return <SafeEmptyState title={section.title} message="No product metrics available." />;
  }
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{section.title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-3">
        {partialWarning ? (
          <div
            role="status"
            className="rounded-[8px] border border-[var(--wf-warning)]/30 bg-[var(--wf-warning-bg)] px-3 py-2 text-xs text-[var(--wf-warning)]"
          >
            {partialWarning}
          </div>
        ) : null}
        <div className="overflow-x-auto" tabIndex={0} aria-label={section.title}>
          <table className="wf-table w-full text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--wf-border)] text-[10px] uppercase text-[var(--wf-text-muted)]">
                <th className="py-1.5 pr-3">#</th>
                <th className="py-1.5 pr-3">Product</th>
                <th className="py-1.5 pr-3">Category</th>
                <th className="py-1.5 pr-3 text-right">Units Sold</th>
                <th className="py-1.5 pr-3 text-right">Avg Price</th>
                <th className="py-1.5 pr-3 text-right">Share</th>
                <th className="py-1.5 text-right">Revenue</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--wf-border)]">
              {products.map((p) => (
                <tr key={String(p.product_id)}>
                  <td className="py-2 pr-3 font-mono">{String(p.rank)}</td>
                  <td className="py-2 pr-3 font-medium text-[var(--wf-text)]">{String(p.name)}</td>
                  <td className="py-2 pr-3 text-[var(--wf-text-muted)]">{String(p.category)}</td>
                  <td className="py-2 pr-3 text-right font-mono">{String(p.units_sold)}</td>
                  <td className="py-2 pr-3 text-right font-mono">
                    {formatCurrencyCents(Number(p.average_selling_price_cents ?? 0))}
                  </td>
                  <td className="py-2 pr-3 text-right font-mono">
                    {(Number(p.revenue_contribution_bps ?? 0) / 100).toFixed(1)}%
                  </td>
                  <td className="py-2 text-right font-mono font-semibold text-[var(--wf-primary)]">
                    {formatCurrencyCents(Number(p.revenue_cents ?? 0))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </CardContent>
    </Card>
  );
}

function RevenueSummaryCard({ section, artifact }: WorkspaceSectionRenderProps) {
  if (!artifact) {
    return <SafeEmptyState title={section.title} message="Revenue summary unavailable." />;
  }
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{section.title}</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <MetricTile
            label="Gross Revenue"
            value={formatCurrencyCents(Number(artifact.gross_revenue_cents ?? 0))}
          />
          <MetricTile
            label="Net Revenue"
            value={formatCurrencyCents(Number(artifact.net_revenue_cents ?? 0))}
          />
          <MetricTile
            label="Total Transactions"
            value={String(artifact.total_transactions ?? 0)}
          />
          <MetricTile
            label="Success Rate"
            value={`${(Number(artifact.success_rate_bps ?? 0) / 100).toFixed(2)}%`}
          />
        </div>
      </CardContent>
    </Card>
  );
}

function RevenueTrendChartCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const points = (artifact?.points as Array<Record<string, unknown>> | undefined) ?? [];
  if (!artifact || points.length === 0) {
    return <SafeEmptyState title={section.title} message="No trend data points in period." />;
  }
  const chartData = points.map((p) => ({
    date: String(p.bucket_date).slice(5),
    revenueDollars: Number((Number(p.revenue_cents ?? 0) / 100).toFixed(2)),
  }));
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center gap-2 pb-2">
        <TrendingUp className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
        <CardTitle className="text-sm">{section.title} ($)</CardTitle>
      </CardHeader>
      <CardContent>
        <div className="h-56 w-full" aria-label="Revenue trend chart">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={chartData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--wf-chart-grid)" />
              <XAxis dataKey="date" tick={{ fontSize: 11, fill: "var(--wf-chart-axis)" }} />
              <YAxis
                tick={{ fontSize: 11, fill: "var(--wf-chart-axis)" }}
                tickFormatter={(v) => formatCompactCurrencyAxis(Number(v))}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: "var(--wf-chart-tooltip-bg)",
                  borderColor: "var(--wf-chart-tooltip-border)",
                  color: "var(--wf-text)",
                  borderRadius: "8px",
                  fontSize: "12px",
                }}
                formatter={(value) => [
                  formatCurrencyCents(Math.round(Number(value ?? 0) * 100)),
                  "Settled Revenue",
                ]}
              />
              <Area
                type="monotone"
                dataKey="revenueDollars"
                name="Settled Revenue"
                stroke="var(--wf-chart-1)"
                fill="var(--wf-selected)"
              />
            </AreaChart>
          </ResponsiveContainer>
        </div>
      </CardContent>
    </Card>
  );
}

function ReportSummaryCard({ section, artifact }: WorkspaceSectionRenderProps) {
  if (!artifact) {
    return <SafeEmptyState title={section.title} message="Report record unavailable." />;
  }
  return (
    <Card className="border-[var(--wf-success)]/30 bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center gap-2 pb-2">
        <ShieldCheck className="h-4 w-4 text-[var(--wf-success)]" aria-hidden="true" />
        <CardTitle className="text-sm">{String(artifact.title ?? section.title)}</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-3">
        <MetricTile label="Report Type" value={String(artifact.report_type ?? "revenue_summary")} />
        <MetricTile
          label="Net Revenue"
          value={formatCurrencyCents(Number(artifact.net_revenue_cents ?? 0))}
        />
        <MetricTile
          label="Transactions"
          value={String(artifact.total_transactions ?? 0)}
        />
      </CardContent>
    </Card>
  );
}

export function validateTrustedExportUrl(endpoint: string, apiBase: string): string | null {
  const trimmed = endpoint.trim();
  if (!trimmed || trimmed.startsWith("//") || trimmed.includes("\\") || trimmed.includes("..")) {
    return null;
  }
  try {
    const base = new URL(apiBase);
    const parsed = new URL(trimmed, base);
    if (parsed.origin !== base.origin) {
      return null;
    }
    if (parsed.pathname !== "/api/v1/reports/export.csv") {
      return null;
    }
    for (const key of parsed.searchParams.keys()) {
      if (key !== "start_date" && key !== "end_date") {
        return null;
      }
    }
    return parsed.toString();
  } catch {
    return null;
  }
}

function ReportDownloadActionCard({ section, artifact }: WorkspaceSectionRenderProps) {
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const rawEndpoint = String(artifact?.export_endpoint ?? artifact?.download_endpoint ?? "");
  const trustedUrl = validateTrustedExportUrl(rawEndpoint, API_BASE);
  if (!artifact || !trustedUrl) {
    return <SafeEmptyState title={section.title} message="Export endpoint unavailable." />;
  }

  async function handleDownload() {
    if (downloading || !trustedUrl) return;
    setDownloading(true);
    setError(null);
    let objectUrl: string | null = null;
    try {
      const token = await getAccessToken();
      const res = await fetch(trustedUrl, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!res.ok) {
        throw new Error(`Export failed (${res.status})`);
      }
      const blob = await res.blob();
      objectUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objectUrl;
      a.download = "wayfold-report-export.csv";
      a.click();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Download failed.");
    } finally {
      if (objectUrl) {
        URL.revokeObjectURL(objectUrl);
      }
      setDownloading(false);
    }
  }

  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="pb-2">
        <CardTitle className="text-sm">{section.title}</CardTitle>
      </CardHeader>
      <CardContent className="space-y-2">
        <p className="text-xs text-[var(--wf-text-muted)]">
          Formula-sanitized live transaction ledger CSV scoped to the verified reporting period.
        </p>
        <Button
          type="button"
          size="sm"
          variant="primary"
          disabled={downloading}
          onClick={handleDownload}
        >
          <FileDown className="h-3.5 w-3.5" aria-hidden="true" />
          {downloading ? "Downloading..." : "Download CSV"}
        </Button>
        {error ? <p className="text-xs text-[var(--wf-error)]">{error}</p> : null}
      </CardContent>
    </Card>
  );
}

function GenericDetailCard({ section, artifact }: WorkspaceSectionRenderProps) {
  if (!artifact) {
    return <SafeEmptyState title={section.title} message="Details unavailable." />;
  }
  const entries = Object.entries(artifact).filter(
    ([k, v]) => k !== "artifact_type" && (typeof v === "string" || typeof v === "number" || typeof v === "boolean")
  );
  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-row items-center gap-2 pb-2">
        <CheckCircle2 className="h-4 w-4 text-[var(--wf-success)]" aria-hidden="true" />
        <CardTitle className="text-sm">{section.title}</CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
          {entries.slice(0, 9).map(([k, v]) => (
            <div key={k} className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 p-2">
              <dt className="text-[10px] uppercase text-[var(--wf-text-muted)]">{k.replace(/_/g, " ")}</dt>
              <dd className="mt-0.5 font-mono font-medium text-[var(--wf-text)]">{String(v)}</dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

function MetricTile({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/70 p-3">
      <p className="text-[11px] font-medium text-[var(--wf-text-muted)]">{label}</p>
      <p className="mt-1 font-mono text-sm font-semibold text-[var(--wf-text)]">{value}</p>
    </div>
  );
}

export const WORKSPACE_COMPONENT_REGISTRY: Record<string, WorkspaceComponentRenderer> = {
  failure_investigation_findings: FailureInvestigationFindingsCard,
  failure_analysis_panel: FailureInvestigationFindingsCard,
  failure_reason_distribution: FailureReasonDistributionCard,
  evidence_panel: EvidencePanelCard,
  gateway_comparison: GatewayComparisonCard,
  gateway_comparison_chart: GatewayComparisonCard,
  affected_customers_table: AffectedCustomersCard,
  transactions_table: TransactionsTableCard,
  highest_value_transactions_table: TransactionsTableCard,
  product_ranking_cards: ProductRankingCardsCard,
  product_comparison_chart: ProductComparisonChartCard,
  product_comparison_table: ProductComparisonTableCard,
  revenue_summary: RevenueSummaryCard,
  metric_cards: RevenueSummaryCard,
  kpi_summary_grid: RevenueSummaryCard,
  revenue_trend_chart: RevenueTrendChartCard,
  report_summary_card: ReportSummaryCard,
  report_download_action: ReportDownloadActionCard,
  report_download_card: ReportDownloadActionCard,
  transaction_detail_card: GenericDetailCard,
  customer_detail_card: GenericDetailCard,
  customer_activity_summary: GenericDetailCard,
  customers_table: GenericDetailCard,
  products_table: GenericDetailCard,
};

export function WorkspaceSectionRenderer({ section, artifact }: WorkspaceSectionRenderProps) {
  const Component = WORKSPACE_COMPONENT_REGISTRY[section.component_type];
  if (!Component) {
    return (
      <Card className="border-[var(--wf-warning)]/30 bg-[var(--wf-surface)]">
        <CardHeader className="pb-2">
          <CardTitle className="text-sm">{section.title}</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-xs text-[var(--wf-warning)]">
            Unsupported workspace component type: <code>{section.component_type}</code>.
          </p>
        </CardContent>
      </Card>
    );
  }
  return <Component section={section} artifact={artifact} />;
}

export function renderWorkspaceSection(props: WorkspaceSectionRenderProps): ReactNode {
  return <WorkspaceSectionRenderer section={props.section} artifact={props.artifact} />;
}
