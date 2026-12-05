"use client";

import { useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  BarChart3,
  CheckCircle2,
  Clock,
  FileBarChart2,
  Lock,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import Link from "next/link";
import { useMemo, useState } from "react";

import { ErrorState } from "@/components/shared/state-views";
import { StatusBadge } from "@/components/shared/status-badge";
import { Card, CardContent } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import { IntentCommandBar } from "@/features/intents/intent-command-bar";
import type { WorkflowPreviewState } from "@/features/intents/workflow-plan-preview";
import { formatUtcDateTime } from "@/lib/format";
import { QUERY_STALE_TIMES } from "@/lib/query-policies";
import { cn } from "@/lib/utils";
import { intentsApi } from "@/services/intents";
import { workspaceApi } from "@/services/workspace";
import type { IntentPlanResponse, StudioCapabilityItem } from "@/types/intent";

interface ObjectiveStarter {
  id: string;
  title: string;
  objective: string;
  description: string;
  requiredActions: string[];
  icon: typeof AlertTriangle;
}

const OBJECTIVE_STARTERS: ObjectiveStarter[] = [
  {
    id: "investigate-failures",
    title: "Investigate operational failures",
    objective:
      "Investigate failed transactions over the last seven days and identify affected customers.",
    description: "Analyze failure patterns and identify affected customers.",
    requiredActions: ["query_transactions", "analyze_failures", "get_affected_customers"],
    icon: AlertTriangle,
  },
  {
    id: "compare-products",
    title: "Compare business performance",
    objective: "Compare the top three products by revenue over the last 30 days.",
    description: "Rank products and compare their performance in an adaptive workspace.",
    requiredActions: ["rank_products", "compare_products"],
    icon: BarChart3,
  },
  {
    id: "operational-report",
    title: "Prepare an operational report",
    objective: "Generate a revenue report for the previous calendar month.",
    description: "Prepare an approval-controlled report with export capabilities.",
    requiredActions: ["generate_report"],
    icon: FileBarChart2,
  },
];

type SpineStepStatus = "conceptual" | "done" | "active" | "blocked" | "pending";

interface SpineStep {
  key: string;
  label: string;
  status: SpineStepStatus;
  hint: string;
}

function deriveExecutionSpine(
  planOutcome: IntentPlanResponse | null,
  workflowState: WorkflowPreviewState | null
): { steps: SpineStep[]; isLive: boolean } {
  if (!planOutcome) {
    return {
      isLive: false,
      steps: [
        { key: "understand", label: "Understand", status: "conceptual", hint: "Compile objective" },
        { key: "plan", label: "Plan", status: "conceptual", hint: "Build DAG" },
        { key: "authorize", label: "Authorize", status: "conceptual", hint: "RBAC & approval" },
        { key: "execute", label: "Execute", status: "conceptual", hint: "Allowlisted actions" },
        { key: "verify", label: "Verify", status: "conceptual", hint: "Check invariants" },
      ],
    };
  }

  if (planOutcome.outcome === "clarification_required") {
    return {
      isLive: true,
      steps: [
        { key: "understand", label: "Understand", status: "active", hint: "Clarification needed" },
        { key: "plan", label: "Plan", status: "pending", hint: "Awaiting input" },
        { key: "authorize", label: "Authorize", status: "pending", hint: "RBAC & approval" },
        { key: "execute", label: "Execute", status: "pending", hint: "Allowlisted actions" },
        { key: "verify", label: "Verify", status: "pending", hint: "Check invariants" },
      ],
    };
  }

  if (planOutcome.outcome === "denied" || planOutcome.outcome === "unsupported") {
    return {
      isLive: true,
      steps: [
        { key: "understand", label: "Understand", status: "done", hint: "Compiled" },
        {
          key: "plan",
          label: "Plan",
          status: planOutcome.plan ? "done" : "blocked",
          hint: planOutcome.outcome === "unsupported" ? "Unsupported" : "Evaluated",
        },
        {
          key: "authorize",
          label: "Authorize",
          status: "blocked",
          hint: planOutcome.outcome === "denied" ? "Role denied" : "Not executable",
        },
        { key: "execute", label: "Execute", status: "pending", hint: "Not started" },
        { key: "verify", label: "Verify", status: "pending", hint: "Not started" },
      ],
    };
  }

  const wfStatus = workflowState?.status ?? planOutcome.plan?.status ?? "planned";
  const requiresApproval =
    workflowState?.requiresApproval ?? planOutcome.plan?.requires_approval ?? false;
  const approvalStatus =
    workflowState?.approvalStatus ??
    planOutcome.plan?.approval_status ??
    (requiresApproval ? "pending" : "not_required");
  const verificationStatus = workflowState?.verificationStatus ?? null;

  const isAuthorized =
    !requiresApproval ||
    approvalStatus === "approved" ||
    wfStatus === "running" ||
    wfStatus === "completed" ||
    wfStatus === "partially_completed";

  const isExecuted =
    wfStatus === "completed" ||
    wfStatus === "partially_completed" ||
    wfStatus === "failed" ||
    wfStatus === "interrupted";

  const isVerified =
    verificationStatus === "passed" ||
    verificationStatus === "partial" ||
    wfStatus === "completed" ||
    wfStatus === "partially_completed";

  return {
    isLive: true,
    steps: [
      { key: "understand", label: "Understand", status: "done", hint: "Intent compiled" },
      { key: "plan", label: "Plan", status: "done", hint: "DAG ready" },
      {
        key: "authorize",
        label: "Authorize",
        status:
          wfStatus === "rejected" || wfStatus === "cancelled"
            ? "blocked"
            : isAuthorized
              ? "done"
              : "active",
        hint: requiresApproval
          ? approvalStatus === "approved"
            ? "Approved"
            : wfStatus === "rejected"
              ? "Rejected"
              : "Approval required"
          : "RBAC permitted",
      },
      {
        key: "execute",
        label: "Execute",
        status:
          wfStatus === "running" || wfStatus === "recovering"
            ? "active"
            : wfStatus === "failed" || wfStatus === "interrupted"
              ? "blocked"
              : isExecuted
                ? "done"
                : "pending",
        hint:
          wfStatus === "running"
            ? "Streaming"
            : wfStatus === "completed"
              ? "Completed"
              : wfStatus === "partially_completed"
                ? "Partial"
                : wfStatus === "failed"
                  ? "Failed"
                  : "Awaiting run",
      },
      {
        key: "verify",
        label: "Verify",
        status: isVerified
          ? "done"
          : wfStatus === "failed"
            ? "blocked"
            : "pending",
        hint: verificationStatus
          ? `Status: ${verificationStatus}`
          : isVerified
            ? "Verified"
            : "Pending",
      },
    ],
  };
}

export function IntentCanvasView() {
  const [starterSelection, setStarterSelection] = useState<{
    text: string;
    nonce: number;
  } | null>(null);
  const [planOutcome, setPlanOutcome] = useState<IntentPlanResponse | null>(null);
  const [workflowState, setWorkflowState] = useState<WorkflowPreviewState | null>(null);

  const meQuery = useQuery({
    queryKey: ["auth", "me"],
    queryFn: workspaceApi.getMe,
    staleTime: QUERY_STALE_TIMES.authMe,
  });

  const studioQuery = useQuery({
    queryKey: ["intelligence", "studio-metadata"],
    queryFn: () => intentsApi.getStudioMetadata(),
    staleTime: QUERY_STALE_TIMES.studioMetadata,
    retry: false,
  });

  const recentWorkflowsQuery = useQuery({
    queryKey: ["workflows", "recent", 5],
    queryFn: () => intentsApi.listWorkflows({ page: 1, page_size: 5 }),
    staleTime: QUERY_STALE_TIMES.workflows,
  });

  const capabilityMap = useMemo(() => {
    const map = new Map<string, StudioCapabilityItem>();
    for (const cap of studioQuery.data?.capabilities ?? []) {
      map.set(cap.action_id, cap);
    }
    return map;
  }, [studioQuery.data]);

  const effectiveRole =
    studioQuery.data?.engine.effective_role ?? meQuery.data?.role ?? null;

  const spine = useMemo(
    () => deriveExecutionSpine(planOutcome, workflowState),
    [planOutcome, workflowState]
  );

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      {/* SECTION A — OBJECTIVE HEADER */}
      <section aria-labelledby="intent-canvas-heading" className="space-y-2 pt-1">
        <p className="font-mono text-[11px] font-semibold uppercase tracking-[0.14em] text-[var(--wf-primary)]">
          YOUR OBJECTIVE. YOUR EXECUTION PATH.
        </p>
        <h1
          id="intent-canvas-heading"
          className="font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)] sm:text-3xl"
        >
          What will you accomplish?
        </h1>
        <p className="text-sm text-[var(--wf-text-secondary)]">
          Express a goal. Wayfold constructs the execution path.
        </p>
      </section>

      {/* SECTION B — PRIMARY OBJECTIVE COMPOSER (+ Section 8 Planning/Execution) */}
      <section aria-label="Primary objective composer">
        <IntentCommandBar
          variant="canvas"
          hideExamples
          externalObjective={starterSelection}
          onPlanOutcome={(outcome) => {
            setPlanOutcome(outcome);
            if (!outcome || outcome.outcome !== "planned") {
              setWorkflowState(null);
            }
          }}
          onWorkflowStateChange={setWorkflowState}
        />
      </section>

      {/* SECTION C — EXECUTION SPINE */}
      <section aria-label="Execution spine">
        <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
          <CardContent className="space-y-3 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-mono text-[11px] font-semibold uppercase tracking-wider text-[var(--wf-text-muted)]">
                {spine.isLive ? "Workflow Execution Spine" : "Conceptual Execution Spine"}
              </span>
              <span className="inline-flex items-center gap-1.5 font-mono text-[11px] text-[var(--wf-text-secondary)]">
                <Lock className="h-3 w-3 text-[var(--wf-accent)]" aria-hidden="true" />
                Mutations require approval before execution
              </span>
            </div>

            <ol className="grid grid-cols-1 gap-2 sm:grid-cols-5">
              {spine.steps.map((step, idx) => (
                <li
                  key={step.key}
                  className={cn(
                    "relative flex items-center justify-between gap-2 rounded-[8px] border px-3 py-2 text-xs sm:flex-col sm:items-start sm:justify-start sm:gap-1",
                    step.status === "done"
                      ? "border-[var(--wf-success)]/40 bg-[var(--wf-success-bg)]/50"
                      : step.status === "active"
                        ? "border-[var(--wf-primary)] bg-[var(--wf-selected)]"
                        : step.status === "blocked"
                          ? "border-[var(--wf-error)]/40 bg-[var(--wf-error-bg)]/50"
                          : "border-[var(--wf-border)] bg-[var(--wf-bg)]/70"
                  )}
                >
                  <div className="flex items-center gap-1.5">
                    {step.status === "done" ? (
                      <CheckCircle2
                        className="h-3.5 w-3.5 shrink-0 text-[var(--wf-success)]"
                        aria-hidden="true"
                      />
                    ) : step.status === "blocked" ? (
                      <ShieldAlert
                        className="h-3.5 w-3.5 shrink-0 text-[var(--wf-error)]"
                        aria-hidden="true"
                      />
                    ) : (
                      <span className="font-mono text-[10px] font-semibold text-[var(--wf-primary)]">
                        0{idx + 1}
                      </span>
                    )}
                    <span className="font-heading font-semibold text-[var(--wf-text)]">
                      {step.label}
                    </span>
                  </div>
                  <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">
                    {step.hint}
                  </span>
                </li>
              ))}
            </ol>
          </CardContent>
        </Card>
      </section>

      {/* SECTION D — OBJECTIVE STARTERS */}
      <section aria-labelledby="objective-starters-heading" className="space-y-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2
            id="objective-starters-heading"
            className="font-heading text-sm font-semibold text-[var(--wf-text)]"
          >
            Objective Starters
          </h2>
          <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
            {effectiveRole
              ? `Role context: ${effectiveRole}`
              : "Role capabilities checked on plan"}
          </span>
        </div>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          {OBJECTIVE_STARTERS.map((starter) => {
            const Icon = starter.icon;
            const metadataReady = Boolean(studioQuery.data && !studioQuery.isError);
            const caps = starter.requiredActions
              .map((id) => capabilityMap.get(id))
              .filter((c): c is StudioCapabilityItem => Boolean(c));

            const restrictedCap = metadataReady
              ? caps.find((c) => !c.available_for_current_role)
              : undefined;
            const isRestricted = Boolean(restrictedCap);
            const requiresApproval = metadataReady && caps.some((c) => c.requires_approval);

            return (
              <button
                key={starter.id}
                type="button"
                disabled={isRestricted}
                aria-disabled={isRestricted}
                onClick={() => {
                  if (isRestricted) return;
                  setStarterSelection({ text: starter.objective, nonce: Date.now() });
                }}
                className={cn(
                  "group flex flex-col justify-between rounded-[10px] border p-4 text-left transition-colors",
                  isRestricted
                    ? "cursor-not-allowed border-[var(--wf-border)] bg-[var(--wf-bg)]/60 opacity-75"
                    : "border-[var(--wf-border)] bg-[var(--wf-surface)] hover:border-[var(--wf-primary)]/50 hover:bg-[var(--wf-hover)]/40"
                )}
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <Icon
                      className="h-4 w-4 text-[var(--wf-primary)]"
                      aria-hidden="true"
                    />
                    {!metadataReady ? (
                      <span className="rounded-[4px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[10px] text-[var(--wf-text-muted)]">
                        Verified at plan
                      </span>
                    ) : isRestricted ? (
                      <span className="inline-flex items-center gap-1 rounded-[4px] bg-[var(--wf-error-bg)] px-2 py-0.5 font-mono text-[10px] font-semibold text-[var(--wf-error)]">
                        <Lock className="h-2.5 w-2.5" aria-hidden="true" />
                        Restricted{effectiveRole ? ` (${effectiveRole})` : ""}
                      </span>
                    ) : requiresApproval ? (
                      <span className="inline-flex items-center gap-1 rounded-[4px] bg-[var(--wf-warning-bg)] px-2 py-0.5 font-mono text-[10px] font-semibold text-[var(--wf-warning)]">
                        <ShieldCheck className="h-2.5 w-2.5" aria-hidden="true" />
                        Approval required
                      </span>
                    ) : (
                      <span className="rounded-[4px] bg-[var(--wf-selected)] px-2 py-0.5 font-mono text-[10px] font-medium text-[var(--wf-primary)]">
                        Permitted
                      </span>
                    )}
                  </div>

                  <h3 className="mt-3 font-heading text-sm font-bold text-[var(--wf-text)]">
                    {starter.title}
                  </h3>
                  <p className="mt-1 text-xs leading-relaxed text-[var(--wf-text-secondary)]">
                    {starter.description}
                  </p>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-[var(--wf-border)] pt-2.5">
                  <span className="truncate font-mono text-[11px] text-[var(--wf-text-muted)]">
                    {isRestricted
                      ? restrictedCap?.restriction_reason ?? "Not permitted for current role"
                      : "Populate composer"}
                  </span>
                  {!isRestricted ? (
                    <ArrowRight
                      className="h-3.5 w-3.5 shrink-0 text-[var(--wf-primary)] transition-transform group-hover:translate-x-0.5"
                      aria-hidden="true"
                    />
                  ) : null}
                </div>
              </button>
            );
          })}
        </div>
      </section>

      {/* SECTION 9 — CONTINUE YOUR WORK (RECENT WORKFLOWS) */}
      <section aria-labelledby="recent-workflows-heading" className="space-y-3">
        <div className="flex items-center justify-between gap-2">
          <h2
            id="recent-workflows-heading"
            className="font-heading text-sm font-semibold text-[var(--wf-text)]"
          >
            Continue Your Work
          </h2>
          <Link
            href="/workflows"
            className="inline-flex items-center gap-1 text-xs font-medium text-[var(--wf-primary)] hover:underline"
          >
            <span>View All Workflows</span>
            <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
          </Link>
        </div>

        {recentWorkflowsQuery.isLoading ? (
          <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
            <CardContent className="space-y-2.5 p-4">
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
              <Skeleton className="h-10 w-full" />
            </CardContent>
          </Card>
        ) : recentWorkflowsQuery.isError ? (
          <ErrorState
            title="Could not load recent workflows"
            message={recentWorkflowsQuery.error.message}
            onRetry={() => recentWorkflowsQuery.refetch()}
          />
        ) : !recentWorkflowsQuery.data || recentWorkflowsQuery.data.items.length === 0 ? (
          <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
            <CardContent className="p-5 text-center text-xs text-[var(--wf-text-muted)]">
              No recent workflows yet. Submit an objective above to plan and execute your first
              workflow.
            </CardContent>
          </Card>
        ) : (
          <Card className="overflow-hidden border-[var(--wf-border)] bg-[var(--wf-surface)]">
            <ul className="divide-y divide-[var(--wf-border)]">
              {recentWorkflowsQuery.data.items.slice(0, 5).map((wf) => {
                const isWorkspaceReady =
                  wf.status === "completed" || wf.status === "partially_completed";
                return (
                  <li
                    key={wf.id}
                    className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 space-y-1">
                      <p className="truncate text-sm font-medium text-[var(--wf-text)]">
                        {wf.intent_text}
                      </p>
                      <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--wf-text-muted)]">
                        <StatusBadge status={wf.status} />
                        <span className="inline-flex items-center gap-1 font-mono text-[11px]">
                          <Clock className="h-3 w-3" aria-hidden="true" />
                          {formatUtcDateTime(wf.updated_at || wf.created_at)}
                        </span>
                      </div>
                    </div>
                    <Link
                      href={`/workflows/${wf.id}`}
                      className="inline-flex shrink-0 items-center gap-1 self-start rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-3 py-1.5 text-xs font-medium text-[var(--wf-primary)] transition-colors hover:bg-[var(--wf-selected)] sm:self-center"
                    >
                      <span>{isWorkspaceReady ? "Open Workspace" : "Inspect"}</span>
                      <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Link>
                  </li>
                );
              })}
            </ul>
          </Card>
        )}
      </section>
    </div>
  );
}
