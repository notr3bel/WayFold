"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  Ban,
  CheckCircle2,
  Clock,
  Lock,
  Play,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ContextProvenanceStrip } from "@/features/intents/context-provenance-strip";
import { WorkflowExecutionPanel } from "@/features/intents/workflow-execution-panel";
import { formatIstDateTime } from "@/lib/format";
import { QUERY_STALE_TIMES } from "@/lib/query-policies";
import { cn } from "@/lib/utils";
import { ApiError } from "@/services/api-client";
import { intentsApi } from "@/services/intents";
import type {
  DemoFaultConfig,
  DemoFaultScenario,
  WorkflowExecutionResponse,
  WorkflowPlanDetail,
} from "@/types/intent";
import { WorkflowGraph } from "@/features/intents/workflow-graph";

export interface WorkflowPreviewState {
  status: string;
  verificationStatus?: string | null;
  requiresApproval?: boolean;
  approvalStatus?: string;
}

export function WorkflowPlanPreview({
  plan,
  onCancelled,
  onStateChange,
}: {
  plan: WorkflowPlanDetail;
  onCancelled?: () => void;
  onStateChange?: (state: WorkflowPreviewState) => void;
}) {
  const queryClient = useQueryClient();
  const streamAbortRef = useRef<AbortController | null>(null);
  useEffect(() => {
    return () => {
      streamAbortRef.current?.abort();
    };
  }, []);
  const [selectedStepKey, setSelectedStepKey] = useState<string | null>(
    plan.steps[0]?.step_key ?? null
  );
  const [localStatus, setLocalStatus] = useState(plan.status);
  const [approvalStatus, setApprovalStatus] = useState(
    plan.approval_status ?? (plan.requires_approval ? "pending" : "not_required")
  );
  const [executionResult, setExecutionResult] = useState<WorkflowExecutionResponse | null>(null);
  const [liveStatuses, setLiveStatuses] = useState<
    Record<string, { status: string; duration_ms?: number | null }>
  >({});
  const [progressText, setProgressText] = useState<string | null>(null);
  const [execError, setExecError] = useState<string | null>(null);
  const [showRawJson, setShowRawJson] = useState(false);
  const [demoFaultEnabled, setDemoFaultEnabled] = useState(false);
  const [demoStepKey, setDemoStepKey] = useState<string>(plan.steps[0]?.step_key ?? "");
  const [demoScenario, setDemoScenario] = useState<DemoFaultScenario>("transient_timeout");
  const [demoConfirmed, setDemoConfirmed] = useState(false);

  const demoCapabilitiesQuery = useQuery({
    queryKey: ["demo-fault-capabilities"],
    queryFn: () => intentsApi.getDemoFaultCapabilities(),
    staleTime: QUERY_STALE_TIMES.staticCapabilities,
    retry: false,
  });

  const hasPersistedExecution =
    localStatus === "completed" ||
    localStatus === "partially_completed" ||
    localStatus === "interrupted" ||
    localStatus === "failed";

  const persistedExecutionQuery = useQuery({
    queryKey: ["workflow-execution", plan.workflow_id],
    queryFn: () => intentsApi.getWorkflowExecution(plan.workflow_id),
    enabled: hasPersistedExecution && executionResult === null,
  });

  const activeExecution = executionResult ?? persistedExecutionQuery.data ?? null;

  useEffect(() => {
    onStateChange?.({
      status: localStatus,
      verificationStatus: activeExecution?.verification_status ?? null,
      requiresApproval: plan.requires_approval,
      approvalStatus,
    });
  }, [
    localStatus,
    approvalStatus,
    activeExecution?.verification_status,
    plan.requires_approval,
    onStateChange,
  ]);

  const cancelMutation = useMutation({
    mutationFn: () => intentsApi.cancelWorkflow(plan.workflow_id),
    onSuccess: (res) => {
      setLocalStatus(res.status);
      setExecError(null);
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
      onCancelled?.();
    },
  });

  const approveMutation = useMutation({
    mutationFn: () => intentsApi.approveWorkflow(plan.workflow_id),
    onSuccess: (res) => {
      setLocalStatus(res.status);
      setApprovalStatus(res.approval_status);
      setExecError(null);
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
      queryClient.invalidateQueries({ queryKey: ["workflow", plan.workflow_id] });
    },
    onError: (err: Error) => {
      setExecError(err.message);
    },
  });

  const rejectMutation = useMutation({
    mutationFn: () => intentsApi.rejectWorkflow(plan.workflow_id, "Rejected by operator"),
    onSuccess: (res) => {
      setLocalStatus(res.status);
      setApprovalStatus(res.approval_status);
      setExecError(null);
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
      queryClient.invalidateQueries({ queryKey: ["workflow", plan.workflow_id] });
    },
    onError: (err: Error) => {
      setExecError(err.message);
    },
  });

  const executeMutation = useMutation({
    mutationFn: async () => {
      const idempotencyKey = `ui-${plan.workflow_id}-${plan.plan_version}`;
      const demoConfig: DemoFaultConfig | null =
        demoFaultEnabled && demoConfirmed && demoStepKey
          ? { step_key: demoStepKey, scenario: demoScenario, fail_attempts: 1 }
          : null;
      if (typeof intentsApi.streamExecuteWorkflow === "function") {
        const controller = new AbortController();
        streamAbortRef.current = controller;
        try {
          const streamed = await intentsApi.streamExecuteWorkflow(plan.workflow_id, {
            idempotency_key: idempotencyKey,
            demo_fault_injection: demoConfig,
            signal: controller.signal,
            onEvent: (ev) => {
              if (ev.step_key && ev.status) {
                const stepKey = ev.step_key;
                const status = ev.status;
                setLiveStatuses((prev) => ({
                  ...prev,
                  [stepKey]: { status, duration_ms: ev.duration_ms },
                }));
              }
              if (ev.event_type === "workflow.started") {
                setProgressText(`Executing ${ev.total_steps ?? plan.steps.length} actions...`);
              } else if (ev.event_type === "step.started" && ev.action_id) {
                setProgressText(`Running ${ev.action_id}...`);
              } else if (ev.event_type === "retry.scheduled" && ev.action_id) {
                setProgressText(
                  `Retry #${ev.attempt ?? 2} scheduled for ${ev.action_id} (${ev.backoff_ms ?? 0}ms)...`
                );
              } else if (ev.event_type === "fallback.selected" && ev.fallback_action_id) {
                setProgressText(`Switching to registered fallback ${ev.fallback_action_id}...`);
              } else if (ev.event_type === "checkpoint.reused" && ev.step_key) {
                setProgressText(`Reused verified checkpoint for ${ev.step_key}...`);
              } else if (ev.event_type === "step.completed" && ev.action_id) {
                setProgressText(`Verified ${ev.action_id} (${ev.duration_ms ?? 0}ms)`);
              } else if (ev.event_type === "workflow.interrupted") {
                setProgressText("Execution interrupted; checkpoints preserved.");
              }
            },
          });
          if (streamed) return streamed;
          const postStream = await intentsApi.getWorkflowExecution(plan.workflow_id);
          if (postStream.status !== "planned" && postStream.status !== "awaiting_approval") {
            return postStream;
          }
        } catch (err) {
          if (err instanceof ApiError) {
            throw err;
          }
          if (err instanceof DOMException && err.name === "AbortError") {
            throw err;
          }
          // Transport interruption: reconcile authoritative persisted status before any fallback execution
          let latest: WorkflowExecutionResponse | null = null;
          try {
            for (let poll = 0; poll < 8; poll++) {
              latest = await intentsApi.getWorkflowExecution(plan.workflow_id);
              if (
                latest.status === "completed" ||
                latest.status === "partially_completed" ||
                latest.status === "failed" ||
                latest.status === "interrupted" ||
                latest.status === "cancelled"
              ) {
                return latest;
              }
              if (latest.status === "planned" || latest.status === "awaiting_approval") {
                break;
              }
              await new Promise((r) => setTimeout(r, 400));
            }
          } catch {
            throw err;
          }
          if (latest && (latest.status === "running" || latest.status === "recovering")) {
            return latest;
          }
        } finally {
          if (streamAbortRef.current === controller) {
            streamAbortRef.current = null;
          }
        }
      }
      return intentsApi.executeWorkflow(plan.workflow_id, idempotencyKey, demoConfig);
    },
    onSuccess: (res) => {
      setExecutionResult(res);
      setLocalStatus(res.status);
      setProgressText(null);
      if (res.approval_status) {
        setApprovalStatus(res.approval_status);
      }
      setExecError(null);
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
      queryClient.invalidateQueries({ queryKey: ["workflow", plan.workflow_id] });
      queryClient.invalidateQueries({ queryKey: ["workflow-execution", plan.workflow_id] });
      queryClient.invalidateQueries({ queryKey: ["workflow-workspace", plan.workflow_id] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
    onError: (err: Error) => {
      setProgressText(null);
      setExecError(err.message);
    },
  });

  const resumeMutation = useMutation({
    mutationFn: () => intentsApi.resumeWorkflow(plan.workflow_id),
    onSuccess: (res) => {
      setExecutionResult(res);
      setLocalStatus(res.status);
      setExecError(null);
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      queryClient.invalidateQueries({ queryKey: ["audit-logs"] });
      queryClient.invalidateQueries({ queryKey: ["workflow", plan.workflow_id] });
      queryClient.invalidateQueries({ queryKey: ["workflow-execution", plan.workflow_id] });
      queryClient.invalidateQueries({ queryKey: ["workflow-workspace", plan.workflow_id] });
      queryClient.invalidateQueries({ queryKey: ["reports"] });
    },
    onError: (err: Error) => {
      setExecError(err.message);
    },
  });

  const canModify =
    (localStatus === "planned" || localStatus === "awaiting_approval") &&
    plan.permission_outcome === "allowed";
  const needsApproval = plan.requires_approval && approvalStatus !== "approved";
  const isBusy =
    executeMutation.isPending ||
    resumeMutation.isPending ||
    approveMutation.isPending ||
    rejectMutation.isPending ||
    cancelMutation.isPending;

  const selectedStep =
    plan.steps.find((s) => s.step_key === selectedStepKey) ?? plan.steps[0] ?? null;

  return (
    <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle className="text-base">{plan.objective}</CardTitle>
            <span
              className={cn(
                "inline-flex items-center gap-1 rounded-[6px] border px-2 py-0.5 font-mono text-[11px] font-medium uppercase",
                localStatus === "cancelled"
                  ? "border-[var(--wf-text-muted)]/30 bg-[var(--wf-surface-muted)] text-[var(--wf-text-muted)]"
                  : plan.permission_outcome === "denied"
                    ? "border-[var(--wf-error)]/30 bg-[var(--wf-error)]/10 text-[var(--wf-error)]"
                    : "border-[var(--wf-success)]/30 bg-[var(--wf-success)]/10 text-[var(--wf-success)]"
              )}
            >
              {localStatus === "cancelled" ? (
                <Ban className="h-3 w-3" aria-hidden="true" />
              ) : plan.permission_outcome === "denied" ? (
                <ShieldAlert className="h-3 w-3" aria-hidden="true" />
              ) : (
                <CheckCircle2 className="h-3 w-3" aria-hidden="true" />
              )}
              {localStatus}
            </span>
          </div>
          <p className="mt-1 font-mono text-[11px] text-[var(--wf-text-muted)]">
            Plan {plan.workflow_id} • v{plan.plan_version} • {formatIstDateTime(plan.created_at)}
          </p>
          <div className="mt-2">
            <ContextProvenanceStrip
              sourceWorkflowId={plan.source_workflow_id}
              sourceWorkflowObjective={plan.source_workflow_objective}
              provenance={plan.context_provenance}
            />
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canModify ? (
            <Button
              variant="secondary"
              size="sm"
              disabled={isBusy}
              onClick={() => cancelMutation.mutate()}
            >
              <Ban className="h-3.5 w-3.5" />
              {cancelMutation.isPending ? "Cancelling..." : "Cancel Plan"}
            </Button>
          ) : null}

          {canModify && needsApproval ? (
            <>
              <Button
                variant="secondary"
                size="sm"
                disabled={isBusy}
                onClick={() => rejectMutation.mutate()}
              >
                <Ban className="h-3.5 w-3.5" />
                {rejectMutation.isPending ? "Rejecting..." : "Reject"}
              </Button>
              <Button
                variant="primary"
                size="sm"
                disabled={isBusy}
                onClick={() => approveMutation.mutate()}
              >
                <ShieldCheck className="h-3.5 w-3.5" />
                {approveMutation.isPending ? "Approving..." : "Approve Plan"}
              </Button>
            </>
          ) : null}

          {canModify && !needsApproval ? (
            <Button
              variant="primary"
              size="sm"
              disabled={isBusy}
              onClick={() => executeMutation.mutate()}
            >
              <Play className="h-3.5 w-3.5" />
              {executeMutation.isPending ? "Executing..." : "Execute Workflow"}
            </Button>
          ) : null}

          {localStatus === "completed" || localStatus === "partially_completed" ? (
            <Link href={`/workflows/${plan.workflow_id}`}>
              <Button variant="primary" size="sm">
                Open Adaptive Workspace
                <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
              </Button>
            </Link>
          ) : null}
        </div>
      </CardHeader>

      <CardContent className="space-y-5">
        {/* Metadata Grid */}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <MetaTile
            label="Normalized Window"
            value={plan.normalized_intent.time_label}
            sub={`${plan.normalized_intent.period_start.slice(0, 10)} → ${plan.normalized_intent.period_end.slice(0, 10)}`}
          />
          <MetaTile
            label="Permission Scope"
            value={`${plan.authoritative_role} (${plan.permission_outcome})`}
            sub={`Risk: ${plan.risk_level}`}
          />
          <MetaTile
            label="Optimization"
            value={`${plan.cost_estimate.optimized_action_count} actions`}
            sub={
              plan.cost_estimate.eliminated_redundant_actions > 0
                ? `${plan.cost_estimate.eliminated_redundant_actions} redundant merged • ~${plan.cost_estimate.estimated_db_round_trips} DB round trips`
                : `~${plan.cost_estimate.estimated_db_round_trips} est. DB round trips`
            }
          />
          <MetaTile
            label="Planning Diagnostics"
            value={`${plan.diagnostics.total_latency_ms}ms total`}
            sub={
              plan.diagnostics.provider_model
                ? `${plan.diagnostics.provider_model} (${plan.diagnostics.compiler_latency_ms}ms AI / ${plan.diagnostics.planner_latency_ms}ms planner)`
                : `Deterministic (${plan.diagnostics.planner_latency_ms}ms)`
            }
          />
        </div>

        {/* DAG / Ordered List */}
        <WorkflowGraph
          steps={plan.steps}
          parallelGroups={plan.parallel_groups}
          selectedStepKey={selectedStep?.step_key ?? null}
          onSelectStep={setSelectedStepKey}
          stepResults={activeExecution?.steps}
          liveStatuses={liveStatuses}
        />

        {/* Selected Step Inspector */}
        {selectedStep ? (
          <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {selectedStep.planning_status === "blocked_by_policy" ? (
                  <Lock className="h-4 w-4 text-[var(--wf-error)]" />
                ) : (
                  <Clock className="h-4 w-4 text-[var(--wf-primary)]" />
                )}
                <h4 className="font-heading text-sm font-semibold text-[var(--wf-text)]">
                  Step {selectedStep.step_index + 1}: {selectedStep.action_name}
                </h4>
              </div>
              <span className="font-mono text-xs text-[var(--wf-text-muted)]">
                {selectedStep.action_id}
              </span>
            </div>
            <p className="mt-1 text-xs text-[var(--wf-text-muted)]">{selectedStep.description}</p>

            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                    Validated Parameters
                  </p>
                  <button
                    type="button"
                    onClick={() => setShowRawJson((prev) => !prev)}
                    className="font-mono text-[10px] text-[var(--wf-primary)] hover:underline"
                  >
                    {showRawJson ? "Readable view" : "Raw JSON"}
                  </button>
                </div>
                {showRawJson ? (
                  <pre className="mt-1 overflow-x-auto rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] p-2.5 font-mono text-[11px] text-[var(--wf-text)]">
                    {JSON.stringify(selectedStep.parameters, null, 2)}
                  </pre>
                ) : (
                  <dl className="mt-1 divide-y divide-[var(--wf-border)] rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] text-xs">
                    {Object.entries(selectedStep.parameters).filter(([, v]) => v !== null && v !== undefined).length === 0 ? (
                      <div className="px-3 py-2 text-[var(--wf-text-muted)]">No parameters</div>
                    ) : (
                      Object.entries(selectedStep.parameters)
                        .filter(([, v]) => v !== null && v !== undefined)
                        .map(([k, v]) => (
                          <div key={k} className="flex items-center justify-between gap-2 px-3 py-1.5">
                            <dt className="font-medium capitalize text-[var(--wf-text-muted)]">
                              {k.replace(/_/g, " ")}
                            </dt>
                            <dd className="break-all font-mono text-[11px] text-[var(--wf-text)]">
                              {String(v)}
                            </dd>
                          </div>
                        ))
                    )}
                  </dl>
                )}
              </div>
              <div className="space-y-2 text-xs">
                <div>
                  <span className="font-semibold text-[var(--wf-text-muted)]">Dependencies: </span>
                  <span className="font-mono text-[var(--wf-text)]">
                    {selectedStep.depends_on.length > 0
                      ? selectedStep.depends_on.join(", ")
                      : "None (root step)"}
                  </span>
                </div>
                <div>
                  <span className="font-semibold text-[var(--wf-text-muted)]">Produced Artifacts: </span>
                  <span className="font-mono text-[var(--wf-text)]">
                    {selectedStep.output_artifacts.join(", ") || "None"}
                  </span>
                </div>
                <div>
                  <span className="font-semibold text-[var(--wf-text-muted)]">Planning Status: </span>
                  <span className="font-mono text-[var(--wf-text)]">
                    {selectedStep.planning_status}
                  </span>
                </div>
              </div>
            </div>
          </div>
        ) : null}

        {execError ? (
          <div className="rounded-[8px] border border-[var(--wf-error)]/30 bg-[var(--wf-error)]/10 px-3.5 py-2.5 text-xs text-[var(--wf-error)]">
            {execError}
          </div>
        ) : null}

        {executeMutation.isPending ? (
          <div
            role="status"
            aria-live="polite"
            className="rounded-[8px] border border-[var(--wf-primary)]/20 bg-[var(--wf-selected)]/50 px-3.5 py-2.5 text-xs text-[var(--wf-primary)]"
          >
            {progressText ?? "Executing validated workflow DAG against PostgreSQL..."}
          </div>
        ) : null}

        {demoCapabilitiesQuery.data?.enabled && canModify && !needsApproval ? (
          <div className="rounded-[8px] border border-[var(--wf-accent)]/30 bg-[var(--wf-accent)]/5 p-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <label className="flex items-center gap-2 font-medium text-[var(--wf-text)]">
                <input
                  type="checkbox"
                  checked={demoFaultEnabled}
                  onChange={(e) => {
                    setDemoFaultEnabled(e.target.checked);
                    if (!e.target.checked) setDemoConfirmed(false);
                  }}
                />
                <span>Controlled demo failure — synthetic fault injection</span>
              </label>
            </div>
            {demoFaultEnabled ? (
              <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-3">
                <select
                  aria-label="Target action for synthetic fault"
                  value={demoStepKey}
                  onChange={(e) => setDemoStepKey(e.target.value)}
                  className="h-8 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-2 text-xs text-[var(--wf-text)]"
                >
                  {plan.steps.map((s) => (
                    <option key={s.step_key} value={s.step_key}>
                      {s.step_key}: {s.action_id}
                    </option>
                  ))}
                </select>
                <select
                  aria-label="Synthetic fault scenario"
                  value={demoScenario}
                  onChange={(e) => setDemoScenario(e.target.value as DemoFaultScenario)}
                  className="h-8 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-2 text-xs text-[var(--wf-text)]"
                >
                  <option value="transient_timeout">Transient timeout (auto-recover)</option>
                  <option value="permanent_failure">Permanent failure (safe stop)</option>
                  <option value="fallback_trigger">Fallback path trigger</option>
                  <option value="simulated_interruption">Simulated interruption (resume)</option>
                </select>
                <label className="flex items-center gap-1.5 text-[11px] text-[var(--wf-text)]">
                  <input
                    type="checkbox"
                    checked={demoConfirmed}
                    onChange={(e) => setDemoConfirmed(e.target.checked)}
                  />
                  Confirm synthetic fault
                </label>
              </div>
            ) : null}
          </div>
        ) : null}

        {activeExecution ? (
          <WorkflowExecutionPanel
            execution={activeExecution}
            onResume={() => resumeMutation.mutate()}
            isResuming={resumeMutation.isPending}
          />
        ) : null}

        {plan.diagnostics.optimization_notes.length > 0 ? (
          <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3.5 py-2.5 text-xs text-[var(--wf-text-muted)]">
            <strong className="text-[var(--wf-text)]">Optimizer Notes:</strong>{" "}
            {plan.diagnostics.optimization_notes.join(" ")}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

function MetaTile({
  label,
  value,
  sub,
}: {
  label: string;
  value: string;
  sub: string;
}) {
  return (
    <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/70 p-3">
      <p className="text-[11px] font-medium text-[var(--wf-text-muted)]">{label}</p>
      <p className="mt-1 break-words font-heading text-xs font-semibold text-[var(--wf-text)]">
        {value}
      </p>
      <p className="mt-0.5 break-words font-mono text-[10px] text-[var(--wf-text-muted)]">{sub}</p>
    </div>
  );
}
