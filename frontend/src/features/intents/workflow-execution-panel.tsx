"use client";

import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  FileDown,
  RotateCcw,
  ShieldCheck,
  XCircle,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { formatCurrencyCents } from "@/lib/format";
import { cn } from "@/lib/utils";
import type { WorkflowExecutionResponse, WorkflowStepExecutionResult } from "@/types/intent";

export function WorkflowExecutionPanel({
  execution,
  onResume,
  isResuming = false,
}: {
  execution: WorkflowExecutionResponse;
  onResume?: () => void;
  isResuming?: boolean;
}) {
  const isSuccess = execution.status === "completed";
  const isPartial = execution.status === "partially_completed";
  const isInterrupted = execution.status === "interrupted";
  const rec = execution.recovery_summary;
  const isRecovered = isSuccess && Boolean(rec?.recovered);

  return (
    <div className="space-y-4 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/50 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          {isSuccess ? (
            <ShieldCheck className="h-4 w-4 text-[var(--wf-success)]" />
          ) : isPartial ? (
            <AlertTriangle className="h-4 w-4 text-[var(--wf-warning)]" />
          ) : (
            <XCircle className="h-4 w-4 text-[var(--wf-error)]" />
          )}
          <h4 className="font-heading text-sm font-semibold text-[var(--wf-text)]">
            Execution Results
          </h4>
          <span
            className={cn(
              "rounded-[6px] border px-2 py-0.5 font-mono text-[10px] font-medium uppercase",
              isSuccess
                ? "border-[var(--wf-success)]/30 bg-[var(--wf-success)]/10 text-[var(--wf-success)]"
                : isPartial
                  ? "border-[var(--wf-warning)]/30 bg-[var(--wf-warning)]/10 text-[var(--wf-warning)]"
                  : "border-[var(--wf-error)]/30 bg-[var(--wf-error)]/10 text-[var(--wf-error)]"
            )}
          >
            {execution.status}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-3 font-mono text-[11px] text-[var(--wf-text-muted)]">
          {execution.execution_duration_ms !== null ? (
            <span>Duration: {execution.execution_duration_ms}ms</span>
          ) : null}
          {execution.verification_status ? (
            <span>Verification: {execution.verification_status.toUpperCase()}</span>
          ) : null}
        </div>
      </div>

      {execution.result_summary ? (
        <p className="text-xs text-[var(--wf-text)]">{execution.result_summary}</p>
      ) : null}

      {isRecovered ? (
        <div className="rounded-[6px] border border-[var(--wf-success)]/30 bg-[var(--wf-success)]/10 px-3 py-2 text-xs text-[var(--wf-primary)]">
          <p className="font-semibold">Workflow recovered successfully.</p>
          <p className="mt-0.5 text-[11px] text-[var(--wf-text)]">
            Recovered failures: {rec?.recovered_failures ?? 0} • Retry attempts:{" "}
            {rec?.retry_attempts ?? 0} • Fallbacks: {rec?.fallback_count ?? 0} • Reused
            checkpoints: {rec?.checkpoint_reuse_count ?? 0} • Verification:{" "}
            {execution.verification_status?.toUpperCase() ?? "PASSED"} • Duration:{" "}
            {execution.execution_duration_ms ?? 0}ms
          </p>
        </div>
      ) : null}

      {execution.error_message ? (
        <div className="rounded-[6px] border border-[var(--wf-error)]/30 bg-[var(--wf-error)]/10 px-3 py-2 text-xs text-[var(--wf-error)]">
          <strong>{execution.error_code ?? "ERROR"}:</strong> {execution.error_message}
        </div>
      ) : null}

      {execution.can_resume && onResume ? (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[var(--wf-warning)]/30 bg-[var(--wf-warning)]/10 px-3 py-2 text-xs text-[var(--wf-text)]">
          <span>
            {execution.steps.some((s) => s.status === "succeeded")
              ? isInterrupted
                ? "Execution was interrupted; verified checkpoints are preserved for safe resumption."
                : "Workflow can be safely resumed from verified checkpoints."
              : "Workflow can be resumed; no completed checkpoints exist yet so pending actions will run."}
          </span>
          <Button
            type="button"
            size="sm"
            onClick={onResume}
            disabled={isResuming}
            className="gap-1.5"
          >
            <RotateCcw className="h-3.5 w-3.5" aria-hidden="true" />
            {isResuming ? "Resuming..." : "Resume Workflow"}
          </Button>
        </div>
      ) : !execution.can_resume &&
        execution.status === "failed" &&
        execution.recovery_ineligibility_reason ? (
        <div className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 py-2 text-xs text-[var(--wf-text-muted)]">
          {execution.recovery_ineligibility_reason}
        </div>
      ) : null}

      {/* Per-step execution breakdown */}
      <div className="divide-y divide-[var(--wf-border)] rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)]">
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
  const attempts = step.recovery_metadata?.attempt_history ?? [];
  return (
    <div className="space-y-1 px-3 py-2.5">
      <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          {step.status === "succeeded" ? (
            <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[var(--wf-success)]" />
          ) : step.status === "failed" ? (
            <XCircle className="h-3.5 w-3.5 shrink-0 text-[var(--wf-error)]" />
          ) : (
            <Clock className="h-3.5 w-3.5 shrink-0 text-[var(--wf-text-muted)]" />
          )}
          <span className="text-xs font-medium text-[var(--wf-text)]">
            {step.step_index + 1}. {step.action_name}
          </span>
          <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">({step.action_id})</span>
          {(step.attempt_count ?? 0) > 1 ? (
            <span className="rounded bg-[var(--wf-selected)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--wf-primary)]">
              {step.attempt_count} attempts
            </span>
          ) : null}
          {step.recovery_metadata?.fallback_used ? (
            <span className="rounded bg-[var(--wf-warning)]/15 px-1.5 py-0.5 font-mono text-[10px] text-[var(--wf-warning)]">
              Fallback: {step.recovery_metadata.fallback_action_id}
            </span>
          ) : null}
          {step.recovery_metadata?.simulated ? (
            <span className="rounded bg-[var(--wf-accent)]/15 px-1.5 py-0.5 font-mono text-[10px] text-[var(--wf-accent)]">
              Simulated Fault
            </span>
          ) : null}
        </div>
        <div className="flex flex-wrap items-center gap-2 font-mono text-[11px] text-[var(--wf-text-muted)]">
          <span className="uppercase">{step.status}</span>
          {step.duration_ms !== null ? <span>• {step.duration_ms}ms</span> : null}
          {step.verification_status ? (
            <span>• verify:{step.verification_status}</span>
          ) : null}
          {step.error_message ? (
            <span className="text-[var(--wf-error)]">• {step.error_message}</span>
          ) : null}
        </div>
      </div>
      {attempts.length > 0 ? (
        <div className="ml-5 space-y-0.5 border-l-2 border-[var(--wf-border)] pl-2.5 text-[11px] text-[var(--wf-text-muted)]">
          {attempts.map((att, idx) => (
            <p key={`${step.step_key}-att-${idx}`}>
              Attempt {String(att.attempt ?? idx + 1)}: {String(att.error_code ?? "FAILED")} —{" "}
              {String(att.message ?? "")}
            </p>
          ))}
        </div>
      ) : null}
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
      <div className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-3.5 text-xs">
        <p className="font-heading font-semibold text-[var(--wf-text)]">
          Failure Analysis ({String(artifact.failed_transaction_count ?? 0)} failed /{" "}
          {String(artifact.total_transactions_in_scope ?? 0)} in scope)
        </p>
        {facts.length > 0 ? (
          <ul className="mt-2 list-disc space-y-1 pl-4 text-[var(--wf-text)]">
            {facts.map((f, i) => (
              <li key={i}>{f}</li>
            ))}
          </ul>
        ) : null}
        {findings.length > 0 ? (
          <div className="mt-2 rounded-[6px] border border-[var(--wf-primary)]/20 bg-[var(--wf-selected)]/50 p-2.5 text-[var(--wf-primary)]">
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
      <div className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-3.5 text-xs">
        <p className="font-heading font-semibold text-[var(--wf-text)]">
          Product Comparison (metric: {String(artifact.ranking_metric ?? "revenue")})
        </p>
        <div className="mt-2 overflow-x-auto">
          <table className="wf-table w-full text-left">
            <thead>
              <tr className="border-b border-[var(--wf-border)] text-[10px] uppercase text-[var(--wf-text-muted)]">
                <th className="py-1 pr-3">#</th>
                <th className="py-1 pr-3">Product</th>
                <th className="py-1 pr-3 text-right">Units</th>
                <th className="py-1 text-right">Revenue</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--wf-border)]">
              {products.map((p) => (
                <tr key={String(p.product_id)}>
                  <td className="py-1.5 pr-3 font-mono">{String(p.rank)}</td>
                  <td className="py-1.5 pr-3 font-medium text-[var(--wf-text)]">{String(p.name)}</td>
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
      <div className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-3.5 text-xs">
        <p className="font-heading font-semibold text-[var(--wf-text)]">
          Transactions ({String(artifact.returned_count ?? records.length)} shown of{" "}
          {String(artifact.total_matching ?? records.length)} matching)
        </p>
        <div className="mt-2 overflow-x-auto">
          <table className="wf-table w-full text-left">
            <thead>
              <tr className="border-b border-[var(--wf-border)] text-[10px] uppercase text-[var(--wf-text-muted)]">
                <th className="py-1 pr-3">Reference</th>
                <th className="py-1 pr-3">Customer</th>
                <th className="py-1 pr-3">Gateway</th>
                <th className="py-1 pr-3">Status</th>
                <th className="py-1 text-right">Amount</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--wf-border)]">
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
      <div className="grid grid-cols-2 gap-2 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-3.5 text-xs sm:grid-cols-4">
        <div>
          <p className="text-[10px] uppercase text-[var(--wf-text-muted)]">Gross Revenue</p>
          <p className="mt-0.5 font-mono font-semibold text-[var(--wf-text)]">
            {formatCurrencyCents(Number(artifact.gross_revenue_cents ?? 0))}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase text-[var(--wf-text-muted)]">Net Revenue</p>
          <p className="mt-0.5 font-mono font-semibold text-[var(--wf-text)]">
            {formatCurrencyCents(Number(artifact.net_revenue_cents ?? 0))}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase text-[var(--wf-text-muted)]">Transactions</p>
          <p className="mt-0.5 font-mono font-semibold text-[var(--wf-text)]">
            {String(artifact.total_transactions ?? 0)}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase text-[var(--wf-text-muted)]">Success Rate</p>
          <p className="mt-0.5 font-mono font-semibold text-[var(--wf-text)]">
            {(Number(artifact.success_rate_bps ?? 0) / 100).toFixed(2)}%
          </p>
        </div>
      </div>
    );
  }

  if (artifactType === "report_record") {
    return (
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-[6px] border border-[var(--wf-success)]/30 bg-[var(--wf-success)]/5 p-3.5 text-xs">
        <div>
          <p className="font-heading font-semibold text-[var(--wf-text)]">{String(artifact.title)}</p>
          <p className="mt-0.5 font-mono text-[11px] text-[var(--wf-text-muted)]">
            Report ID: {String(artifact.report_id)} • Net:{" "}
            {formatCurrencyCents(Number(artifact.net_revenue_cents ?? 0))}
          </p>
        </div>
        <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[var(--wf-primary)]">
          <FileDown className="h-3.5 w-3.5" />
          Persisted & Exportable
        </span>
      </div>
    );
  }

  if (artifactType === "affected_customers") {
    const customers = (artifact.customers as Array<Record<string, unknown>> | undefined) ?? [];
    return (
      <div className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-3.5 text-xs">
        <p className="font-heading font-semibold text-[var(--wf-text)]">
          Affected Customers ({String(artifact.total_affected_customers ?? customers.length)} total •{" "}
          {formatCurrencyCents(Number(artifact.total_affected_amount_cents ?? 0))} impacted)
        </p>
      </div>
    );
  }

  if (artifactType === "workspace_layout") {
    const comps = (artifact.components as Array<Record<string, unknown>> | undefined) ?? [];
    return (
      <div className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3.5 py-2.5 text-xs text-[var(--wf-text-muted)]">
        <strong className="text-[var(--wf-text)]">Workspace Contract ({actionId}):</strong>{" "}
        {comps.length} allowlisted view component(s) prepared for adaptive workspace rendering.
      </div>
    );
  }

  return null;
}
