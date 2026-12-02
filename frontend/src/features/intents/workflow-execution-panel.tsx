"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileDown,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { formatCurrencyCents } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { WorkflowExecutionResponse, WorkflowStepExecutionResult } from "@/types/intent";

export function WorkflowExecutionPanel({
  execution,
}: {
  execution: WorkflowExecutionResponse;
}) {
  const isSuccess = execution.status === "completed";
  const isPartial = execution.status === "partially_completed";

  return (
    <div className="space-y-4 rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF]/50 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {isSuccess ? (
            <ShieldCheck className="h-4 w-4 text-[#287451]" />
          ) : isPartial ? (
            <AlertTriangle className="h-4 w-4 text-[#D97706]" />
          ) : (
            <XCircle className="h-4 w-4 text-[#B63E3E]" />
          )}
          <h4 className="font-heading text-sm font-semibold text-[#243337]">
            Execution Results
          </h4>
          <span
            className={cn(
              "rounded-[6px] border px-2 py-0.5 font-mono text-[10px] font-medium uppercase",
              isSuccess
                ? "border-[#287451]/30 bg-[#287451]/10 text-[#287451]"
                : isPartial
                  ? "border-[#D97706]/30 bg-[#D97706]/10 text-[#D97706]"
                  : "border-[#B63E3E]/30 bg-[#B63E3E]/10 text-[#B63E3E]"
            )}
          >
            {execution.status}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-[#65736F]">
          {execution.execution_duration_ms !== null ? (
            <span>Duration: {execution.execution_duration_ms}ms</span>
          ) : null}
          {execution.verification_status ? (
            <span>Verification: {execution.verification_status.toUpperCase()}</span>
          ) : null}
        </div>
      </div>

      {execution.result_summary ? (
        <p className="text-xs text-[#243337]">{execution.result_summary}</p>
      ) : null}

      {execution.error_message ? (
        <div className="rounded-[6px] border border-[#B63E3E]/30 bg-[#B63E3E]/10 px-3 py-2 text-xs text-[#B63E3E]">
          <strong>{execution.error_code ?? "ERROR"}:</strong> {execution.error_message}
        </div>
      ) : null}

      {/* Per-step execution breakdown */}
      <div className="divide-y divide-[#DDE2DC] rounded-[6px] border border-[#DDE2DC] bg-white">
        {execution.steps.map((step) => (
          <StepExecutionRow key={step.step_key} step={step} />
        ))}
      </div>

      {/* Structured artifact highlights */}
      <div className="space-y-3">
        {execution.steps.map((step) =>
          step.output_artifact ? (
            <ArtifactPreviewCard
              key={`art-${step.step_key}`}
              actionId={step.action_id}
              artifact={step.output_artifact}
            />
          ) : null
        )}
      </div>
    </div>
  );
}

function StepExecutionRow({ step }: { step: WorkflowStepExecutionResult }) {
  return (
    <div className="flex flex-col gap-1 px-3 py-2.5 sm:flex-row sm:items-center sm:justify-between">
      <div className="flex items-center gap-2">
        {step.status === "succeeded" ? (
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#287451]" />
        ) : step.status === "failed" ? (
          <XCircle className="h-3.5 w-3.5 shrink-0 text-[#B63E3E]" />
        ) : (
          <Clock className="h-3.5 w-3.5 shrink-0 text-[#65736F]" />
        )}
        <span className="text-xs font-medium text-[#243337]">
          {step.step_index + 1}. {step.action_name}
        </span>
        <span className="font-mono text-[10px] text-[#65736F]">({step.action_id})</span>
      </div>
      <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-[#65736F]">
        <span className="uppercase">{step.status}</span>
        {step.duration_ms !== null ? <span>• {step.duration_ms}ms</span> : null}
        {step.verification_status ? (
          <span>• verify:{step.verification_status}</span>
        ) : null}
        {step.error_message ? (
          <span className="text-[#B63E3E]">• {step.error_message}</span>
        ) : null}
      </div>
    </div>
  );
}

function ArtifactPreviewCard({
  actionId,
  artifact,
}: {
  actionId: string;
  artifact: Record<string, unknown>;
}) {
  const artifactType = String(artifact.artifact_type ?? "");

  if (artifactType === "failure_analysis") {
    const facts = (artifact.observed_facts as string[] | undefined) ?? [];
    const findings = (artifact.inferred_findings as string[] | undefined) ?? [];
    return (
      <div className="rounded-[6px] border border-[#DDE2DC] bg-white p-3.5 text-xs">
        <p className="font-heading font-semibold text-[#243337]">
          Failure Analysis ({String(artifact.failed_transaction_count ?? 0)} failed /{" "}
          {String(artifact.total_transactions_in_scope ?? 0)} in scope)
        </p>
        {facts.length > 0 ? (
          <ul className="mt-2 list-disc space-y-1 pl-4 text-[#243337]">
            {facts.map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </ul>
        ) : null}
        {findings.length > 0 ? (
          <div className="mt-2 rounded-[6px] border border-[#173E43]/20 bg-[#E6EFED]/50 p-2.5 text-[#173E43]">
            <strong>Inferred Findings ({String(artifact.confidence_level ?? "medium")} confidence):</strong>{" "}
            {findings.join(" ")}
          </div>
        ) : null}
      </div>
    );
  }

  if (artifactType === "product_comparison") {
    const products = (artifact.products as Array<Record<string, unknown>> | undefined) ?? [];
    return (
      <div className="rounded-[6px] border border-[#DDE2DC] bg-white p-3.5 text-xs">
        <p className="font-heading font-semibold text-[#243337]">
          Product Comparison (metric: {String(artifact.ranking_metric ?? "revenue")})
        </p>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-[#DDE2DC] text-[10px] uppercase text-[#65736F]">
                <th className="py-1 pr-3">#</th>
                <th className="py-1 pr-3">Product</th>
                <th className="py-1 pr-3 text-right">Units</th>
                <th className="py-1 text-right">Revenue</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DC]">
              {products.map((p) => (
                <tr key={String(p.product_id)}>
                  <td className="py-1.5 pr-3 font-mono">{String(p.rank)}</td>
                  <td className="py-1.5 pr-3 font-medium text-[#243337]">{String(p.name)}</td>
                  <td className="py-1.5 pr-3 text-right font-mono">{String(p.units_sold)}</td>
                  <td className="py-1.5 text-right font-mono">
                    {formatCurrencyCents(Number(p.revenue_cents ?? 0))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (artifactType === "transaction_set") {
    const records = (artifact.records as Array<Record<string, unknown>> | undefined) ?? [];
    return (
      <div className="rounded-[6px] border border-[#DDE2DC] bg-white p-3.5 text-xs">
        <p className="font-heading font-semibold text-[#243337]">
          Transactions ({String(artifact.returned_count ?? records.length)} shown of{" "}
          {String(artifact.total_matching ?? records.length)} matching)
        </p>
        <div className="mt-2 overflow-x-auto">
          <table className="w-full text-left">
            <thead>
              <tr className="border-b border-[#DDE2DC] text-[10px] uppercase text-[#65736F]">
                <th className="py-1 pr-3">Reference</th>
                <th className="py-1 pr-3">Customer</th>
                <th className="py-1 pr-3">Gateway</th>
                <th className="py-1 pr-3">Status</th>
                <th className="py-1 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DDE2DC]">
              {records.slice(0, 10).map((r) => (
                <tr key={String(r.id)}>
                  <td className="py-1.5 pr-3 font-mono">{String(r.reference)}</td>
                  <td className="py-1.5 pr-3">{String(r.customer_name)}</td>
                  <td className="py-1.5 pr-3">{String(r.payment_gateway)}</td>
                  <td className="py-1.5 pr-3 font-mono uppercase">{String(r.status)}</td>
                  <td className="py-1.5 text-right font-mono">
                    {formatCurrencyCents(Number(r.amount_cents ?? 0))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (artifactType === "revenue_summary") {
    return (
      <div className="grid grid-cols-2 gap-2 rounded-[6px] border border-[#DDE2DC] bg-white p-3.5 text-xs sm:grid-cols-4">
        <div>
          <p className="text-[10px] uppercase text-[#65736F]">Gross Revenue</p>
          <p className="mt-0.5 font-mono font-semibold text-[#243337]">
            {formatCurrencyCents(Number(artifact.gross_revenue_cents ?? 0))}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase text-[#65736F]">Net Revenue</p>
          <p className="mt-0.5 font-mono font-semibold text-[#243337]">
            {formatCurrencyCents(Number(artifact.net_revenue_cents ?? 0))}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase text-[#65736F]">Transactions</p>
          <p className="mt-0.5 font-mono font-semibold text-[#243337]">
            {String(artifact.total_transactions ?? 0)}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase text-[#65736F]">Success Rate</p>
          <p className="mt-0.5 font-mono font-semibold text-[#243337]">
            {(Number(artifact.success_rate_bps ?? 0) / 100).toFixed(2)}%
          </p>
        </div>
      </div>
    );
  }

  if (artifactType === "report_record") {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[#287451]/30 bg-[#287451]/5 p-3.5 text-xs">
        <div>
          <p className="font-heading font-semibold text-[#243337]">{String(artifact.title)}</p>
          <p className="mt-0.5 font-mono text-[11px] text-[#65736F]">
            Report ID: {String(artifact.report_id)} • Net:{" "}
            {formatCurrencyCents(Number(artifact.net_revenue_cents ?? 0))}
          </p>
        </div>
        <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[#173E43]">
          <FileDown className="h-3.5 w-3.5" />
          Persisted & Exportable
        </span>
      </div>
    );
  }

  if (artifactType === "affected_customers") {
    const customers = (artifact.customers as Array<Record<string, unknown>> | undefined) ?? [];
    return (
      <div className="rounded-[6px] border border-[#DDE2DC] bg-white p-3.5 text-xs">
        <p className="font-heading font-semibold text-[#243337]">
          Affected Customers ({String(artifact.total_affected_customers ?? customers.length)} total •{" "}
          {formatCurrencyCents(Number(artifact.total_affected_amount_cents ?? 0))} impacted)
        </p>
      </div>
    );
  }

  if (artifactType === "workspace_layout") {
    const comps = (artifact.components as Array<Record<string, unknown>> | undefined) ?? [];
    return (
      <div className="rounded-[6px] border border-[#DDE2DC] bg-white px-3.5 py-2.5 text-xs text-[#65736F]">
        <strong className="text-[#243337]">Workspace Contract ({actionId}):</strong>{" "}
        {comps.length} allowlisted view component(s) prepared for adaptive workspace rendering.
      </div>
    );
  }

  return null;
}
