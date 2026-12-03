"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Calendar,
  CheckCircle2,
  GitBranch,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { motion, useReducedMotion } from "motion/react";
import Link from "next/link";
import { useState } from "react";

import { ErrorState, TableSkeleton } from "@/components/shared/state-views";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { WorkflowPlanPreview } from "@/features/intents/workflow-plan-preview";
import { WorkspaceSectionRenderer } from "@/features/workspace/component-registry";
import { ExecutionInspector } from "@/features/workspace/execution-inspector";
import { cn } from "@/lib/utils";
import { intentsApi } from "@/services/intents";
import type { IntentPlanResponse, LayoutSpan, WorkspaceSectionSpec } from "@/types/intent";

const LAYOUT_SPAN_CLASSES: Record<LayoutSpan, string> = {
  full: "col-span-12",
  wide: "col-span-12 lg:col-span-8",
  half: "col-span-12 lg:col-span-6",
  third: "col-span-12 lg:col-span-4",
};

const SPAN_UNITS: Record<LayoutSpan, number> = {
  full: 12,
  wide: 8,
  half: 6,
  third: 4,
};

const STATUS_LABELS: Record<string, string> = {
  planned: "Planned",
  awaiting_approval: "Awaiting Approval",
  running: "Running",
  completed: "Completed",
  partially_completed: "Partially Completed",
  failed: "Failed",
  cancelled: "Cancelled",
  expired: "Expired",
};

const VERIFICATION_LABELS: Record<string, string> = {
  passed: "Verified",
  partial: "Partially Verified",
  failed: "Verification Failed",
  skipped: "Verification Skipped",
};

const VARIANT_LABELS: Record<string, string> = {
  investigation: "Failure Investigation",
  comparison: "Comparative Analysis",
  report: "Revenue Report",
  search: "Transaction Search",
  customer_analysis: "Customer Analysis",
  product_analysis: "Product Analysis",
  revenue_analysis: "Revenue Analysis",
  compound_objective: "Compound Analysis",
  general_results: "Execution Results",
};

function computeEffectiveSpanClasses(sections: WorkspaceSectionSpec[]): string[] {
  const result: string[] = new Array(sections.length).fill("col-span-12");
  let idx = 0;
  while (idx < sections.length) {
    const current = sections[idx];
    if (!current) break;
    const span = current.layout_span;
    const units = SPAN_UNITS[span] ?? 12;
    if (units === 12) {
      result[idx] = "col-span-12";
      idx += 1;
      continue;
    }
    // Check if the next section fits alongside this one in a 12-column row
    const next = sections[idx + 1];
    const nextUnits = next ? (SPAN_UNITS[next.layout_span] ?? 12) : 12;
    if (next && units + nextUnits <= 12) {
      result[idx] = LAYOUT_SPAN_CLASSES[span] ?? "col-span-12";
      result[idx + 1] = LAYOUT_SPAN_CLASSES[next.layout_span] ?? "col-span-12";
      idx += 2;
    } else {
      // Promote lone wide/half/third section to full width to avoid empty grid space
      result[idx] = "col-span-12";
      idx += 1;
    }
  }
  return result;
}

export function AdaptiveWorkspaceView({ workflowId }: { workflowId: string }) {
  const shouldReduceMotion = useReducedMotion();
  const [followUpPlan, setFollowUpPlan] = useState<IntentPlanResponse | null>(null);
  const [followUpError, setFollowUpError] = useState<string | null>(null);

  const wsQuery = useQuery({
    queryKey: ["workflow-workspace", workflowId],
    queryFn: () => intentsApi.getWorkflowWorkspace(workflowId),
    refetchInterval: (query) => {
      const st = query.state.data?.status;
      return st === "running" ? 1500 : false;
    },
  });

  const followUpMutation = useMutation({
    mutationFn: (objective: string) => intentsApi.plan(objective),
    onSuccess: (res) => {
      setFollowUpError(null);
      setFollowUpPlan(res);
    },
    onError: (err: Error) => {
      setFollowUpError(err.message);
    },
  });

  if (wsQuery.isLoading) {
    return (
      <div className="space-y-4">
        <TableSkeleton rows={6} />
      </div>
    );
  }

  if (wsQuery.isError || !wsQuery.data) {
    return (
      <ErrorState
        message={wsQuery.error instanceof Error ? wsQuery.error.message : "Failed to load workspace."}
        onRetry={() => wsQuery.refetch()}
      />
    );
  }

  const data = wsQuery.data;
  const contract = data.workspace;
  const sections =
    contract.sections && contract.sections.length > 0 ? contract.sections : contract.components;
  const layoutVariant = contract.layout_variant ?? contract.workspace_type ?? "general_results";
  const contextualActions = contract.contextual_actions ?? [];
  const effectiveSpanClasses = computeEffectiveSpanClasses(sections);
  const statusLabel = STATUS_LABELS[data.status] ?? data.status;
  const verificationLabel =
    VERIFICATION_LABELS[data.verification_status ?? ""] ?? "Pending Verification";
  const variantLabel = VARIANT_LABELS[layoutVariant] ?? layoutVariant.replace(/_/g, " ");

  return (
    <motion.div
      initial={shouldReduceMotion ? false : { opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: shouldReduceMotion ? 0 : 0.2 }}
      className="min-w-0 space-y-5 overflow-x-hidden"
    >
      {/* Navigation & Task Header */}
      <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2 text-xs text-[var(--wf-text-muted)]">
            <Link href="/" className="inline-flex items-center gap-1 hover:text-[var(--wf-primary)]">
              <ArrowLeft className="h-3.5 w-3.5" aria-hidden="true" />
              Overview
            </Link>
            <span>/</span>
            <Link href="/workflows" className="inline-flex items-center gap-1 hover:text-[var(--wf-primary)]">
              <GitBranch className="h-3.5 w-3.5" aria-hidden="true" />
              Workflows
            </Link>
            <span>/</span>
            <span className="rounded-[6px] border border-[var(--wf-primary)]/20 bg-[var(--wf-selected)] px-2 py-0.5 font-mono text-[10px] font-medium uppercase text-[var(--wf-primary)]">
              {variantLabel}
            </span>
          </div>

          <h1 className="font-heading text-2xl font-bold tracking-tight text-[var(--wf-text)]">
            {data.objective}
          </h1>

          <div className="flex flex-wrap items-center gap-3 text-xs text-[var(--wf-text-muted)]">
            <span className="inline-flex items-center gap-1">
              <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
              {data.normalized_time_window}
            </span>
            <span className="inline-flex items-center gap-1 font-medium text-[var(--wf-text)]">
              {data.verification_status === "passed" ? (
                <CheckCircle2 className="h-3.5 w-3.5 text-[var(--wf-success)]" aria-hidden="true" />
              ) : (
                <AlertTriangle className="h-3.5 w-3.5 text-[var(--wf-warning)]" aria-hidden="true" />
              )}
              {statusLabel} • {verificationLabel}
            </span>
            {data.execution_duration_ms !== null ? (
              <span className="font-mono">Executed in {data.execution_duration_ms}ms</span>
            ) : null}
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Link href="/">
            <Button variant="secondary" size="sm">
              Return to Overview
            </Button>
          </Link>
        </div>
      </div>

      {/* If workflow has not executed yet (e.g. planned / awaiting_approval), show Plan Preview */}
      {data.status === "planned" || data.status === "awaiting_approval" || data.status === "running" ? (
        <WorkflowPlanPreview
          plan={data.plan}
          onCancelled={() => wsQuery.refetch()}
        />
      ) : (
        <>
          {/* Intent-Adaptive Workspace Grid */}
          {sections.length === 0 ? (
            <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
              <CardContent className="p-6 text-center text-sm text-[var(--wf-text-muted)]">
                No workspace sections were produced for this execution ({data.status}).
              </CardContent>
            </Card>
          ) : (
            <div className="grid grid-cols-12 gap-4">
              {sections.map((section, index) => {
                const spanClass = effectiveSpanClasses[index] ?? "col-span-12";
                const artifact = data.artifacts[section.source_artifact];
                return (
                  <div key={section.component_id} className={cn(spanClass, "min-w-0")}>
                    <WorkspaceSectionRenderer section={section} artifact={artifact} />
                  </div>
                );
              })}
            </div>
          )}

          {/* Contextual Follow-Up Actions */}
          {contextualActions.length > 0 ? (
            <Card className="border-[var(--wf-border)] bg-[var(--wf-bg)]/70">
              <CardContent className="flex flex-col gap-3 p-4 sm:flex-row sm:items-center sm:justify-between">
                <div className="flex items-center gap-2">
                  <Sparkles className="h-4 w-4 text-[var(--wf-accent)]" aria-hidden="true" />
                  <div>
                    <p className="font-heading text-xs font-semibold uppercase tracking-wide text-[var(--wf-text)]">
                      Contextual Follow-Up Actions
                    </p>
                    <p className="text-xs text-[var(--wf-text-muted)]">
                      Launch a permission-validated workflow from these findings (preserves this workspace in history).
                    </p>
                  </div>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  {contextualActions.map((act) => (
                    <Button
                      key={act.action_key}
                      size="sm"
                      variant="secondary"
                      disabled={followUpMutation.isPending}
                      onClick={() => followUpMutation.mutate(act.objective_template)}
                      title={act.description}
                    >
                      {act.requires_approval ? (
                        <ShieldCheck className="h-3.5 w-3.5 text-[var(--wf-warning)]" aria-hidden="true" />
                      ) : null}
                      {act.label}
                      <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                    </Button>
                  ))}
                </div>
              </CardContent>
            </Card>
          ) : null}

          {followUpError ? (
            <div className="rounded-[8px] border border-[var(--wf-error)]/30 bg-[var(--wf-error)]/10 px-3.5 py-2.5 text-xs text-[var(--wf-error)]">
              {followUpError}
            </div>
          ) : null}

          {followUpPlan?.plan ? (
            <div className="space-y-2">
              <div className="flex items-center justify-between">
                <span className="font-heading text-xs font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                  Follow-Up Workflow
                </span>
                <Button
                  type="button"
                  size="sm"
                  variant="ghost"
                  onClick={() => setFollowUpPlan(null)}
                >
                  Dismiss
                </Button>
              </div>
              <WorkflowPlanPreview key={followUpPlan.plan.workflow_id} plan={followUpPlan.plan} />
            </div>
          ) : null}

          {/* Secondary Execution Inspector */}
          <ExecutionInspector plan={data.plan} execution={data.execution} />
        </>
      )}
    </motion.div>
  );
}
