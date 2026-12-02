"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Ban,
  CheckCircle2,
  Clock,
  Lock,
  Play,
  ShieldAlert,
} from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatUtcDateTime } from "@/lib/format";
import { cn } from "@/lib/utils";
import { intentsApi } from "@/services/intents";
import type { WorkflowPlanDetail } from "@/types/intent";
import { WorkflowGraph } from "@/features/intents/workflow-graph";

export function WorkflowPlanPreview({
  plan,
  onCancelled,
}: {
  plan: WorkflowPlanDetail;
  onCancelled?: () => void;
}) {
  const queryClient = useQueryClient();
  const [selectedStepKey, setSelectedStepKey] = useState<string | null>(
    plan.steps[0]?.step_key ?? null
  );
  const [localStatus, setLocalStatus] = useState(plan.status);
  const [showRawJson, setShowRawJson] = useState(false);

  const cancelMutation = useMutation({
    mutationFn: () => intentsApi.cancelWorkflow(plan.workflow_id),
    onSuccess: (res) => {
      setLocalStatus(res.status);
      queryClient.invalidateQueries({ queryKey: ["workflows"] });
      onCancelled?.();
    },
  });

  const selectedStep =
    plan.steps.find((s) => s.step_key === selectedStepKey) ?? plan.steps[0] ?? null;

  return (
    <Card className="border-[#DDE2DC] bg-white">
      <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <CardTitle className="text-base">{plan.objective}</CardTitle>
            <span
              className={cn(
                "inline-flex items-center gap-1 rounded-[6px] border px-2 py-0.5 font-mono text-[11px] font-medium uppercase",
                localStatus === "cancelled"
                  ? "border-[#65736F]/30 bg-[#65736F]/10 text-[#65736F]"
                  : plan.permission_outcome === "denied"
                    ? "border-[#B63E3E]/30 bg-[#B63E3E]/10 text-[#B63E3E]"
                    : "border-[#287451]/30 bg-[#287451]/10 text-[#287451]"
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
          <p className="mt-1 font-mono text-[11px] text-[#65736F]">
            Plan {plan.workflow_id} • v{plan.plan_version} • {formatUtcDateTime(plan.created_at)}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {localStatus === "planned" && plan.permission_outcome === "allowed" ? (
            <Button
              variant="secondary"
              size="sm"
              disabled={cancelMutation.isPending}
              onClick={() => cancelMutation.mutate()}
            >
              <Ban className="h-3.5 w-3.5" />
              {cancelMutation.isPending ? "Cancelling..." : "Cancel Plan"}
            </Button>
          ) : null}
          <Button
            variant="primary"
            size="sm"
            disabled
            title="Workflow execution will be enabled in Milestone 3"
          >
            <Play className="h-3.5 w-3.5" />
            Execute (Milestone 3)
          </Button>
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
        />

        {/* Selected Step Inspector */}
        {selectedStep ? (
          <div className="rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF]/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {selectedStep.planning_status === "blocked_by_policy" ? (
                  <Lock className="h-4 w-4 text-[#B63E3E]" />
                ) : (
                  <Clock className="h-4 w-4 text-[#173E43]" />
                )}
                <h4 className="font-heading text-sm font-semibold text-[#243337]">
                  Step {selectedStep.step_index + 1}: {selectedStep.action_name}
                </h4>
              </div>
              <span className="font-mono text-xs text-[#65736F]">
                {selectedStep.action_id}
              </span>
            </div>
            <p className="mt-1 text-xs text-[#65736F]">{selectedStep.description}</p>

            <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <p className="text-[11px] font-semibold uppercase tracking-wide text-[#65736F]">
                    Validated Parameters
                  </p>
                  <button
                    type="button"
                    onClick={() => setShowRawJson((prev) => !prev)}
                    className="font-mono text-[10px] text-[#173E43] hover:underline"
                  >
                    {showRawJson ? "Readable view" : "Raw JSON"}
                  </button>
                </div>
                {showRawJson ? (
                  <pre className="mt-1 overflow-x-auto rounded-[6px] border border-[#DDE2DC] bg-white p-2.5 font-mono text-[11px] text-[#243337]">
                    {JSON.stringify(selectedStep.parameters, null, 2)}
                  </pre>
                ) : (
                  <dl className="mt-1 divide-y divide-[#DDE2DC] rounded-[6px] border border-[#DDE2DC] bg-white text-xs">
                    {Object.entries(selectedStep.parameters).filter(([, v]) => v !== null && v !== undefined).length === 0 ? (
                      <div className="px-3 py-2 text-[#65736F]">No parameters</div>
                    ) : (
                      Object.entries(selectedStep.parameters)
                        .filter(([, v]) => v !== null && v !== undefined)
                        .map(([k, v]) => (
                          <div key={k} className="flex items-center justify-between gap-2 px-3 py-1.5">
                            <dt className="font-medium capitalize text-[#65736F]">
                              {k.replace(/_/g, " ")}
                            </dt>
                            <dd className="break-all font-mono text-[11px] text-[#243337]">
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
                  <span className="font-semibold text-[#65736F]">Dependencies: </span>
                  <span className="font-mono text-[#243337]">
                    {selectedStep.depends_on.length > 0
                      ? selectedStep.depends_on.join(", ")
                      : "None (root step)"}
                  </span>
                </div>
                <div>
                  <span className="font-semibold text-[#65736F]">Produced Artifacts: </span>
                  <span className="font-mono text-[#243337]">
                    {selectedStep.output_artifacts.join(", ") || "None"}
                  </span>
                </div>
                <div>
                  <span className="font-semibold text-[#65736F]">Planning Status: </span>
                  <span className="font-mono text-[#243337]">
                    {selectedStep.planning_status}
                  </span>
                </div>
              </div>
            </div>
          </div>
        ) : null}

        {plan.diagnostics.optimization_notes.length > 0 ? (
          <div className="rounded-[8px] border border-[#DDE2DC] bg-white px-3.5 py-2.5 text-xs text-[#65736F]">
            <strong className="text-[#243337]">Optimizer Notes:</strong>{" "}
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
    <div className="rounded-[8px] border border-[#DDE2DC] bg-[#F5F4EF]/70 p-3">
      <p className="text-[11px] font-medium text-[#65736F]">{label}</p>
      <p className="mt-1 break-words font-heading text-xs font-semibold text-[#243337]">
        {value}
      </p>
      <p className="mt-0.5 break-words font-mono text-[10px] text-[#65736F]">{sub}</p>
    </div>
  );
}
