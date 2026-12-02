"use client";

import { ChevronDown, ChevronRight, Terminal } from "lucide-react";
import { useState } from "react";

import { WorkflowGraph } from "@/features/intents/workflow-graph";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { WorkflowExecutionResponse, WorkflowPlanDetail } from "@/types/intent";

export function ExecutionInspector({
  plan,
  execution,
}: {
  plan: WorkflowPlanDetail;
  execution: WorkflowExecutionResponse;
}) {
  const [expanded, setExpanded] = useState(false);
  const [selectedStepKey, setSelectedStepKey] = useState<string | null>(
    plan.steps[0]?.step_key ?? null
  );
  const [showRawJson, setShowRawJson] = useState(false);

  return (
    <Card className="border-[#DDE2DC] bg-white">
      <CardHeader className="py-3">
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          aria-expanded={expanded}
          className="flex w-full items-center justify-between gap-2 text-left"
        >
          <div className="flex items-center gap-2">
            {expanded ? (
              <ChevronDown className="h-4 w-4 text-[#173E43]" aria-hidden="true" />
            ) : (
              <ChevronRight className="h-4 w-4 text-[#173E43]" aria-hidden="true" />
            )}
            <Terminal className="h-4 w-4 text-[#65736F]" aria-hidden="true" />
            <CardTitle className="text-sm">Execution Inspector & Technical Provenance</CardTitle>
          </div>
          <span className="font-mono text-[11px] text-[#4A5653]">
            {execution.steps.length} actions • {execution.execution_duration_ms ?? 0}ms • verify:{" "}
            {execution.verification_status ?? "pending"}
          </span>
        </button>
      </CardHeader>

      {expanded ? (
        <CardContent className="space-y-4 border-t border-[#DDE2DC] pt-4 text-xs">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-[6px] border border-[#DDE2DC] bg-[#F5F4EF]/70 p-2.5">
              <p className="text-[10px] uppercase text-[#65736F]">Workflow ID</p>
              <p className="mt-0.5 truncate font-mono text-[11px] text-[#243337]">
                {execution.workflow_id}
              </p>
            </div>
            <div className="rounded-[6px] border border-[#DDE2DC] bg-[#F5F4EF]/70 p-2.5">
              <p className="text-[10px] uppercase text-[#65736F]">Role & Approval</p>
              <p className="mt-0.5 font-mono text-[11px] text-[#243337]">
                {plan.authoritative_role} • {execution.approval_status ?? "not_required"}
              </p>
            </div>
            <div className="rounded-[6px] border border-[#DDE2DC] bg-[#F5F4EF]/70 p-2.5">
              <p className="text-[10px] uppercase text-[#65736F]">Planning / Execution</p>
              <p className="mt-0.5 font-mono text-[11px] text-[#243337]">
                {plan.diagnostics.total_latency_ms}ms / {execution.execution_duration_ms ?? 0}ms
              </p>
            </div>
            <div className="rounded-[6px] border border-[#DDE2DC] bg-[#F5F4EF]/70 p-2.5">
              <p className="text-[10px] uppercase text-[#65736F]">Model & Version</p>
              <p className="mt-0.5 font-mono text-[11px] text-[#243337]">
                {plan.diagnostics.provider_model ?? "deterministic"} • v{plan.plan_version}
              </p>
            </div>
          </div>

          <WorkflowGraph
            steps={plan.steps}
            parallelGroups={plan.parallel_groups}
            selectedStepKey={selectedStepKey}
            onSelectStep={setSelectedStepKey}
            stepResults={execution.steps}
          />

          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => setShowRawJson((prev) => !prev)}
              className="font-mono text-[11px] text-[#173E43] hover:underline"
            >
              {showRawJson ? "Hide Sanitized JSON" : "Show Sanitized Execution JSON"}
            </button>
          </div>

          {showRawJson ? (
            <pre className="max-h-80 overflow-auto rounded-[6px] border border-[#DDE2DC] bg-[#F5F4EF] p-3 font-mono text-[11px] text-[#243337]">
              {JSON.stringify(
                {
                  workflow_id: execution.workflow_id,
                  status: execution.status,
                  verification_status: execution.verification_status,
                  plan_digest: execution.plan_digest,
                  steps: execution.steps.map((s) => ({
                    step_key: s.step_key,
                    action_id: s.action_id,
                    status: s.status,
                    duration_ms: s.duration_ms,
                    verification_status: s.verification_status,
                    verification_notes: s.verification_notes,
                  })),
                },
                null,
                2
              )}
            </pre>
          ) : null}
        </CardContent>
      ) : null}
    </Card>
  );
}
