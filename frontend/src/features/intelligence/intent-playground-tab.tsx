"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  ArrowUpRight,
  Command,
  HelpCircle,
  Loader2,
  Lock,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { StatusBadge } from "@/components/shared/status-badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { WorkflowGraph } from "@/features/intents/workflow-graph";
import { formatUtcDateTime } from "@/lib/format";
import { intentsApi } from "@/services/intents";
import type { IntentPlanResponse } from "@/types/intent";

const MAX_OBJECTIVE_LENGTH = 500;

const PLAYGROUND_EXAMPLES = [
  "Investigate failed transactions over the last seven days and identify affected customers.",
  "Compare the top three products by revenue over the last 30 days.",
  "Generate a revenue report for the previous calendar month.",
  "Compare payment gateway success rates this month.",
];

export function IntentPlaygroundTab() {
  const queryClient = useQueryClient();
  const abortRef = useRef<AbortController | null>(null);
  const inFlightClarifyRef = useRef(false);
  const requestSeqRef = useRef(0);

  const [objective, setObjective] = useState("");
  const [isPlanning, setIsPlanning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<IntentPlanResponse | null>(null);
  const [selectedStepKey, setSelectedStepKey] = useState<string | null>(null);

  useEffect(() => {
    return () => {
      abortRef.current?.abort();
    };
  }, []);

  async function submitPlan(text: string) {
    const cleaned = text.trim();
    if (cleaned.length < 3) {
      setErrorMsg("Enter an objective of at least 3 characters.");
      return;
    }

    abortRef.current?.abort();
    inFlightClarifyRef.current = false;
    const seq = ++requestSeqRef.current;
    const controller = new AbortController();
    abortRef.current = controller;

    setIsPlanning(true);
    setErrorMsg(null);
    try {
      const response = await intentsApi.plan(cleaned, controller.signal);
      if (controller.signal.aborted || seq !== requestSeqRef.current) return;
      setResult(response);
      setSelectedStepKey(response.plan?.steps[0]?.step_key ?? null);
      if (response.outcome === "planned") {
        queryClient.invalidateQueries({ queryKey: ["workflows"] });
      }
    } catch (err) {
      if (controller.signal.aborted || seq !== requestSeqRef.current) return;
      setErrorMsg(err instanceof Error ? err.message : "Failed to compile objective.");
    } finally {
      if (!controller.signal.aborted && seq === requestSeqRef.current) {
        setIsPlanning(false);
      }
    }
  }

  async function handleClarify(token: string, value: string) {
    if (isPlanning || inFlightClarifyRef.current) return;
    inFlightClarifyRef.current = true;
    abortRef.current?.abort();
    const seq = ++requestSeqRef.current;
    const controller = new AbortController();
    abortRef.current = controller;

    setIsPlanning(true);
    setErrorMsg(null);
    try {
      const response = await intentsApi.clarify(token, value, controller.signal);
      if (controller.signal.aborted || seq !== requestSeqRef.current) return;
      setResult(response);
      setSelectedStepKey(response.plan?.steps[0]?.step_key ?? null);
      if (response.outcome === "planned") {
        queryClient.invalidateQueries({ queryKey: ["workflows"] });
      }
    } catch (err) {
      if (controller.signal.aborted || seq !== requestSeqRef.current) return;
      const msg = err instanceof Error ? err.message : "Clarification failed.";
      if (/expired|not found|already consumed/i.test(msg)) {
        setResult(null);
        setSelectedStepKey(null);
        setErrorMsg(`${msg} Submit your objective again to start a new clarification.`);
      } else {
        setErrorMsg(msg);
      }
    } finally {
      inFlightClarifyRef.current = false;
      if (!controller.signal.aborted && seq === requestSeqRef.current) {
        setIsPlanning(false);
      }
    }
  }

  function handleObjectiveChange(nextValue: string) {
    setObjective(nextValue.slice(0, MAX_OBJECTIVE_LENGTH));
    if (errorMsg) setErrorMsg(null);
    if (inFlightClarifyRef.current || result?.outcome === "clarification_required") {
      requestSeqRef.current += 1;
      abortRef.current?.abort();
      inFlightClarifyRef.current = false;
      setIsPlanning(false);
      if (result?.outcome === "clarification_required") {
        setResult(null);
        setSelectedStepKey(null);
      }
    }
  }

  function handleClear() {
    requestSeqRef.current += 1;
    inFlightClarifyRef.current = false;
    abortRef.current?.abort();
    setObjective("");
    setErrorMsg(null);
    setResult(null);
    setSelectedStepKey(null);
    setIsPlanning(false);
  }

  const plan = result?.outcome === "planned" ? result.plan : null;
  const selectedStep = plan?.steps.find((s) => s.step_key === selectedStepKey) ?? plan?.steps[0];

  return (
    <div className="space-y-5">
      <Card>
        <CardHeader className="pb-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <CardTitle className="text-sm">Plan-Only Intent Compiler &amp; DAG Inspector</CardTitle>
            <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[11px] text-[var(--wf-text-muted)]">
              Compile &amp; Plan Only · Zero Auto-Execution
            </span>
          </div>
        </CardHeader>
        <CardContent className="space-y-3 pt-2">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submitPlan(objective);
            }}
            className="flex flex-col gap-2 sm:flex-row sm:items-center"
          >
            <div className="relative flex-1">
              <Command
                className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[var(--wf-primary)]"
                aria-hidden="true"
              />
              <Input
                value={objective}
                onChange={(e) => handleObjectiveChange(e.target.value)}
                placeholder="Enter a business objective to compile and inspect..."
                aria-label="Business objective for Intent Playground"
                className="pl-9 pr-14"
                disabled={isPlanning}
              />
              <span className="pointer-events-none absolute right-3 top-1/2 -translate-y-1/2 font-mono text-[11px] text-[var(--wf-text-muted)]">
                {objective.length}/{MAX_OBJECTIVE_LENGTH}
              </span>
            </div>

            <div className="flex items-center gap-2">
              {objective || result ? (
                <Button type="button" variant="ghost" size="sm" onClick={handleClear}>
                  <X className="mr-1 h-3.5 w-3.5" aria-hidden="true" />
                  Clear
                </Button>
              ) : null}
              <Button type="submit" disabled={isPlanning || objective.trim().length < 3}>
                {isPlanning ? (
                  <>
                    <Loader2 className="mr-1.5 h-3.5 w-3.5 animate-spin" aria-hidden="true" />
                    Compiling...
                  </>
                ) : (
                  "Compile & Plan"
                )}
              </Button>
            </div>
          </form>

          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs font-medium text-[var(--wf-text-muted)]">Examples:</span>
            {PLAYGROUND_EXAMPLES.map((ex) => (
              <button
                key={ex}
                type="button"
                disabled={isPlanning}
                onClick={() => {
                  setObjective(ex);
                  void submitPlan(ex);
                }}
                className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2.5 py-1 text-left text-xs text-[var(--wf-text)] transition-colors hover:border-[var(--wf-primary)]/40 hover:bg-[var(--wf-hover)] disabled:opacity-50"
              >
                {ex}
              </button>
            ))}
          </div>

          {errorMsg ? (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-[8px] border border-[var(--wf-error)]/30 bg-[var(--wf-error-bg)] px-3 py-2 text-xs text-[var(--wf-error)]"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
              <span>{errorMsg}</span>
            </div>
          ) : null}
        </CardContent>
      </Card>

      {result && result.outcome === "clarification_required" && result.clarification ? (
        <Card className="border-[var(--wf-warning)]/40">
          <CardContent className="space-y-3 p-4">
            <div className="flex items-start gap-2">
              <HelpCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--wf-warning)]" />
              <div>
                <p className="text-sm font-semibold text-[var(--wf-text)]">
                  Clarification Required
                </p>
                <p className="mt-0.5 text-xs text-[var(--wf-text-secondary)]">
                  {result.clarification.question}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              {result.clarification.choices.map((opt) => (
                <Button
                  key={opt.value}
                  variant="secondary"
                  size="sm"
                  disabled={isPlanning}
                  onClick={() => handleClarify(result.clarification!.clarification_token, opt.value)}
                >
                  {opt.label}
                </Button>
              ))}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {result && result.outcome === "unsupported" ? (
        <Card className="border-[var(--wf-warning)]/40">
          <CardContent className="flex items-start gap-2.5 p-4 text-xs">
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--wf-warning)]" />
            <div className="space-y-1">
              <p className="text-sm font-semibold text-[var(--wf-text)]">Unsupported Objective</p>
              <p className="text-[var(--wf-text-secondary)]">{result.message}</p>
              {result.unsupported_capabilities.length > 0 ? (
                <p className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                  Requested outside registry: {result.unsupported_capabilities.join(", ")}
                </p>
              ) : null}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {result && result.outcome === "denied" ? (
        <Card className="border-[var(--wf-error)]/40">
          <CardContent className="flex items-start gap-2.5 p-4 text-xs">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--wf-error)]" />
            <div className="space-y-1">
              <p className="text-sm font-semibold text-[var(--wf-error)]">
                Authorization Denied by PolicyEngine
              </p>
              <p className="text-[var(--wf-text-secondary)]">{result.message}</p>
              {result.denied_reasons.length > 0 ? (
                <ul className="list-inside list-disc space-y-0.5 text-[var(--wf-error)]">
                  {result.denied_reasons.map((r) => (
                    <li key={r}>{r}</li>
                  ))}
                </ul>
              ) : null}
            </div>
          </CardContent>
        </Card>
      ) : null}

      {plan ? (
        <div className="space-y-4">
          <Card>
            <CardHeader className="pb-2">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <CardTitle className="text-sm">Compiled Workflow Plan</CardTitle>
                  <StatusBadge status={plan.status} />
                  <span className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 font-mono text-[11px] text-[var(--wf-text-muted)]">
                    Planned — Not Executed
                  </span>
                </div>
                <Link
                  href={`/workflows/${plan.workflow_id}`}
                  className="inline-flex items-center gap-1 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-3 py-1.5 text-xs font-medium text-[var(--wf-primary)] transition-colors hover:bg-[var(--wf-hover)]"
                >
                  Open in Workflows for Approval &amp; Execution
                  <ArrowUpRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Link>
              </div>
            </CardHeader>

            <CardContent className="space-y-4 pt-2 text-xs">
              <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
                <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 p-3">
                  <p className="font-heading text-[11px] font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                    Normalized Objective &amp; Parameters
                  </p>
                  <dl className="mt-2 space-y-1.5">
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Intent Type</dt>
                      <dd className="font-mono text-[var(--wf-text)]">
                        {plan.normalized_intent.intent_type}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Time Window</dt>
                      <dd className="font-mono text-[var(--wf-text)]">
                        {plan.normalized_intent.time_label}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Resolved UTC Range</dt>
                      <dd className="font-mono text-[11px] text-[var(--wf-text)]">
                        {formatUtcDateTime(plan.normalized_intent.period_start)} →{" "}
                        {formatUtcDateTime(plan.normalized_intent.period_end)}
                      </dd>
                    </div>
                    {plan.normalized_intent.ranking_metric ? (
                      <div className="flex justify-between gap-2">
                        <dt className="text-[var(--wf-text-muted)]">Ranking Metric</dt>
                        <dd className="font-mono text-[var(--wf-text)]">
                          {plan.normalized_intent.ranking_metric} (limit{" "}
                          {plan.normalized_intent.ranking_limit ?? "default"})
                        </dd>
                      </div>
                    ) : null}
                  </dl>
                </div>

                <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 p-3">
                  <p className="font-heading text-[11px] font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                    Explainable Planning &amp; Cost Estimates
                  </p>
                  <dl className="mt-2 space-y-1.5">
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Policy Outcome</dt>
                      <dd className="inline-flex items-center gap-1 font-mono text-[var(--wf-success)]">
                        <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                        {plan.permission_outcome.toUpperCase()} ({plan.authoritative_role})
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Approval Gate</dt>
                      <dd className="inline-flex items-center gap-1 font-mono text-[var(--wf-text)]">
                        {plan.requires_approval ? (
                          <>
                            <Lock className="h-3 w-3 text-[var(--wf-warning)]" aria-hidden="true" />
                            Required ({plan.approval_status ?? "pending"})
                          </>
                        ) : (
                          "Not required (read-only)"
                        )}
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Parallelizable Stages</dt>
                      <dd className="font-mono text-[var(--wf-text)]">
                        {plan.cost_estimate.parallel_groups_count} waves (
                        {plan.cost_estimate.optimized_action_count} steps)
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Deduplicated Actions</dt>
                      <dd className="font-mono text-[var(--wf-text)]">
                        {plan.cost_estimate.eliminated_redundant_actions} eliminated (from{" "}
                        {plan.cost_estimate.original_action_count})
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Estimated DB Round Trips</dt>
                      <dd className="font-mono text-[var(--wf-text)]">
                        ~{plan.cost_estimate.estimated_db_round_trips} (estimated)
                      </dd>
                    </div>
                    <div className="flex justify-between gap-2">
                      <dt className="text-[var(--wf-text-muted)]">Planning Latency</dt>
                      <dd className="font-mono text-[var(--wf-text)]">
                        {plan.diagnostics.total_latency_ms}ms (compiler{" "}
                        {plan.diagnostics.compiler_latency_ms}ms · planner{" "}
                        {plan.diagnostics.planner_latency_ms}ms)
                      </dd>
                    </div>
                  </dl>
                </div>
              </div>

              {plan.diagnostics.optimization_notes.length > 0 ? (
                <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/40 p-3">
                  <p className="font-heading text-[11px] font-semibold uppercase tracking-wide text-[var(--wf-text-muted)]">
                    Planner Optimization Decisions
                  </p>
                  <ul className="mt-1.5 list-inside list-disc space-y-0.5 text-[var(--wf-text-secondary)]">
                    {plan.diagnostics.optimization_notes.map((note) => (
                      <li key={note}>{note}</li>
                    ))}
                  </ul>
                </div>
              ) : null}

              <WorkflowGraph
                steps={plan.steps}
                parallelGroups={plan.parallel_groups}
                selectedStepKey={selectedStep?.step_key ?? null}
                onSelectStep={setSelectedStepKey}
              />

              {selectedStep ? (
                <div className="rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <p className="font-heading text-xs font-semibold text-[var(--wf-text)]">
                      Selected Step: {selectedStep.action_name} (
                      <span className="font-mono">{selectedStep.action_id}</span>)
                    </p>
                    <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                      {selectedStep.is_read_only ? "Read-only" : "Mutation (Approval-Gated)"} ·
                      Risk: {selectedStep.risk_level}
                    </span>
                  </div>
                  <p className="mt-1 text-[var(--wf-text-secondary)]">{selectedStep.description}</p>
                  <div className="mt-2 grid grid-cols-1 gap-2 sm:grid-cols-3">
                    <div>
                      <p className="text-[11px] text-[var(--wf-text-muted)]">Dependencies</p>
                      <p className="font-mono text-[11px] text-[var(--wf-text)]">
                        {selectedStep.depends_on.length > 0
                          ? selectedStep.depends_on.join(", ")
                          : "None"}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-[var(--wf-text-muted)]">Input Artifacts</p>
                      <p className="font-mono text-[11px] text-[var(--wf-text)]">
                        {selectedStep.input_artifacts.length > 0
                          ? selectedStep.input_artifacts.join(", ")
                          : "None"}
                      </p>
                    </div>
                    <div>
                      <p className="text-[11px] text-[var(--wf-text-muted)]">Output Artifacts</p>
                      <p className="font-mono text-[11px] text-[var(--wf-text)]">
                        {selectedStep.output_artifacts.length > 0
                          ? selectedStep.output_artifacts.join(", ")
                          : "None"}
                      </p>
                    </div>
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </div>
      ) : null}
    </div>
  );
}
