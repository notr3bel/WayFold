"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, CheckCircle2, Info, RefreshCw, ShieldAlert } from "lucide-react";
import Link from "next/link";

import { EmptyState, ErrorState } from "@/components/shared/state-views";
import { StatusBadge } from "@/components/shared/status-badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { formatIstDateTime } from "@/lib/format";
import { intentsApi } from "@/services/intents";

const RELIABILITY_MECHANISMS = [
  {
    title: "Transient Failure Classification & Bounded Retry",
    detail:
      "Transient errors (TRANSIENT_TIMEOUT, RATE_LIMITED, DATABASE_UNAVAILABLE) are retried boundedly with exponential backoff up to each action's max_attempts.",
  },
  {
    title: "Permanent Failure Termination & Downstream Skipping",
    detail:
      "Non-retryable permanent errors mark the failing step as failed, skip dependent downstream steps, and persist a clear recovery_ineligibility_reason.",
  },
  {
    title: "Registered Semantically Compatible Fallbacks",
    detail:
      "When primary event-level analysis is unavailable, analyze_failures falls back to analyze_failures_fallback (transaction-level aggregation) without inventing evidence.",
  },
  {
    title: "Checkpoint Persistence & Interrupted Resumption",
    detail:
      "Completed step artifacts are persisted in workflow_steps. Interrupted workflows resume safely from verified checkpoints under atomic execution lease fencing.",
  },
  {
    title: "Idempotent Mutations & Outcome Verification",
    detail:
      "Execution enforces idempotency_key + plan_digest checks, validates schema and tenant invariants via verify_step_outcome, and records append-only AuditLog entries.",
  },
];

export function ExecutionRecoveryTab() {
  const recentQuery = useQuery({
    queryKey: ["workflows", "studio-recent"],
    queryFn: () => intentsApi.listWorkflows({ page: 1, page_size: 5 }),
    staleTime: 30_000,
  });

  return (
    <div className="space-y-5">
      <section aria-labelledby="reliability-heading" className="space-y-3">
        <div>
          <h2
            id="reliability-heading"
            className="font-heading text-sm font-semibold text-[var(--wf-text)]"
          >
            Implemented Reliability &amp; Recovery Guarantees
          </h2>
          <p className="mt-0.5 text-xs text-[var(--wf-text-secondary)]">
            Runtime execution guarantees enforced by WorkflowExecutor, PolicyEngine, and PostgreSQL
            checkpoints.
          </p>
        </div>

        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {RELIABILITY_MECHANISMS.map((item) => (
            <Card key={item.title}>
              <CardContent className="space-y-1.5 p-4 text-xs">
                <div className="flex items-center gap-2">
                  <RefreshCw className="h-3.5 w-3.5 text-[var(--wf-primary)]" aria-hidden="true" />
                  <p className="font-heading font-semibold text-[var(--wf-text)]">{item.title}</p>
                </div>
                <p className="text-[var(--wf-text-secondary)]">{item.detail}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      <Card className="border-[var(--wf-info)]/35">
        <CardContent className="flex items-start gap-2.5 p-4 text-xs">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--wf-info)]" aria-hidden="true" />
          <div className="space-y-1">
            <p className="font-heading font-semibold text-[var(--wf-text)]">
              Execution Verification vs. Evidence Confidence
            </p>
            <p className="text-[var(--wf-text-secondary)]">
              A completed and verified fallback workflow (such as{" "}
              <span className="font-mono">analyze_failures_fallback</span>) can succeed with
              verified transaction aggregates while still reporting{" "}
              <span className="font-mono font-semibold">LOW</span> evidence confidence and an
              explicit <span className="font-mono">fallback_reason</span> when gateway lifecycle
              events are unavailable. Wayfold preserves original confidence and historical
              artifacts rather than inflating findings.
            </p>
          </div>
        </CardContent>
      </Card>

      <section aria-labelledby="recent-executions-heading" className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2
              id="recent-executions-heading"
              className="font-heading text-sm font-semibold text-[var(--wf-text)]"
            >
              Recent Persisted Workflows
            </h2>
            <p className="mt-0.5 text-xs text-[var(--wf-text-secondary)]">
              Bounded recent history (5 records). Open a workflow to inspect step checkpoints,
              recovery events, or adaptive workspaces.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link
              href="/workflows"
              className="inline-flex items-center gap-1 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 py-1.5 text-xs font-medium text-[var(--wf-primary)] hover:bg-[var(--wf-hover)]"
            >
              All Workflows
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
            <Link
              href="/audit-trail"
              className="inline-flex items-center gap-1 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 py-1.5 text-xs font-medium text-[var(--wf-primary)] hover:bg-[var(--wf-hover)]"
            >
              Audit Trail
              <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
            </Link>
          </div>
        </div>

        {recentQuery.isLoading ? (
          <Skeleton className="h-40 w-full" />
        ) : recentQuery.isError ? (
          <ErrorState
            message={
              recentQuery.error instanceof Error
                ? recentQuery.error.message
                : "Unable to load recent workflows."
            }
            onRetry={() => recentQuery.refetch()}
          />
        ) : !recentQuery.data || recentQuery.data.items.length === 0 ? (
          <EmptyState
            title="No persisted workflows yet"
            description="Compile a workflow in the Intent Playground or Overview command bar to inspect persisted runs."
          />
        ) : (
          <Card>
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Persisted Workflow Evidence</CardTitle>
            </CardHeader>
            <CardContent className="divide-y divide-[var(--wf-border)] p-0">
              {recentQuery.data.items.map((wf) => (
                <div
                  key={wf.id}
                  className="flex flex-col justify-between gap-2 px-4 py-3 sm:flex-row sm:items-center"
                >
                  <div className="min-w-0 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge status={wf.status} />
                      <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                        {wf.action_count} step{wf.action_count === 1 ? "" : "s"} · risk{" "}
                        {wf.risk_level}
                      </span>
                      <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                        {formatIstDateTime(wf.created_at)}
                      </span>
                    </div>
                    <p className="truncate text-xs font-medium text-[var(--wf-text)]">
                      {wf.intent_text}
                    </p>
                  </div>
                  <Link
                    href={`/workflows/${wf.id}`}
                    className="inline-flex shrink-0 items-center gap-1 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2.5 py-1.5 text-xs font-medium text-[var(--wf-primary)] hover:bg-[var(--wf-hover)]"
                  >
                    {wf.status === "failed" ? (
                      <ShieldAlert className="h-3.5 w-3.5 text-[var(--wf-error)]" aria-hidden="true" />
                    ) : (
                      <CheckCircle2 className="h-3.5 w-3.5 text-[var(--wf-success)]" aria-hidden="true" />
                    )}
                    Inspect Run
                    <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Link>
                </div>
              ))}
            </CardContent>
          </Card>
        )}
      </section>
    </div>
  );
}
