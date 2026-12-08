"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  Calendar,
  Command,
  GitBranch,
  HelpCircle,
  Loader2,
  ShieldAlert,
  ShieldCheck,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import {
  WorkflowPlanPreview,
  type WorkflowPreviewState,
} from "@/features/intents/workflow-plan-preview";
import { intentsApi } from "@/services/intents";
import type { ContextualActionSpec, IntentPlanResponse } from "@/types/intent";

const MAX_OBJECTIVE_LENGTH = 500;

const EXAMPLE_OBJECTIVES = [
  "Investigate failed transactions over the last seven days and identify affected customers.",
  "Compare the top three products by revenue over the last 30 days.",
  "Compare payment gateway success rates this month.",
  "Generate a revenue report for the previous calendar month.",
  "Show the highest-value failed transactions over the last seven days.",
];

export interface CommandBarSourceContext {
  workflowId: string;
  objective: string;
  timeLabel: string;
  contextualSuggestions?: ContextualActionSpec[];
}

export function IntentCommandBar({
  sourceContext,
  variant = "compact",
  hideExamples = false,
  externalObjective,
  onPlanOutcome,
  onWorkflowStateChange,
}: {
  sourceContext?: CommandBarSourceContext;
  variant?: "compact" | "canvas";
  hideExamples?: boolean;
  externalObjective?: { text: string; nonce: number } | null;
  onPlanOutcome?: (outcome: IntentPlanResponse | null) => void;
  onWorkflowStateChange?: (state: WorkflowPreviewState) => void;
} = {}) {
  const queryClient = useQueryClient();
  const inputRef = useRef<HTMLInputElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const inFlightClarifyRef = useRef(false);
  const requestSeqRef = useRef(0);

  const [objective, setObjective] = useState("");
  const [isPlanning, setIsPlanning] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [result, setResult] = useState<IntentPlanResponse | null>(null);
  const [showExamples, setShowExamples] = useState(!sourceContext);
  const [contextCleared, setContextCleared] = useState(false);
  const [prevExternalNonce, setPrevExternalNonce] = useState<number | null>(null);

  const activeContext = contextCleared ? undefined : sourceContext;
  const isCanvas = variant === "canvas";

  if (externalObjective && externalObjective.nonce !== prevExternalNonce) {
    setPrevExternalNonce(externalObjective.nonce);
    setIsPlanning(false);
    setObjective(externalObjective.text.slice(0, MAX_OBJECTIVE_LENGTH));
    setErrorMsg(null);
    if (result?.outcome === "clarification_required") {
      setResult(null);
      onPlanOutcome?.(null);
    }
  }

  function focusComposer() {
    if (isCanvas) {
      textareaRef.current?.focus();
    } else {
      inputRef.current?.focus();
    }
  }

  useEffect(() => {
    if (!externalObjective) return;
    requestSeqRef.current += 1;
    abortRef.current?.abort();
    inFlightClarifyRef.current = false;
    if (isCanvas) {
      textareaRef.current?.focus();
    } else {
      inputRef.current?.focus();
    }
  }, [externalObjective, isCanvas]);

  useEffect(() => {
    if (
      isCanvas &&
      typeof window !== "undefined" &&
      new URLSearchParams(window.location.search).get("focus") === "1"
    ) {
      textareaRef.current?.focus();
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (isCanvas) {
          textareaRef.current?.focus();
        } else {
          inputRef.current?.focus();
        }
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      abortRef.current?.abort();
    };
  }, [isCanvas]);

  async function submitPlan(text: string) {
    if (isPlanning) return;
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
      const response = await intentsApi.plan(
        cleaned,
        controller.signal,
        activeContext?.workflowId ?? null
      );
      if (controller.signal.aborted || seq !== requestSeqRef.current) return;
      setResult(response);
      onPlanOutcome?.(response);
      if (response.outcome === "planned") {
        setShowExamples(false);
        queryClient.invalidateQueries({ queryKey: ["workflows"] });
      }
    } catch (err) {
      if (controller.signal.aborted || seq !== requestSeqRef.current) return;
      setErrorMsg(err instanceof Error ? err.message : "Failed to plan workflow.");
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
      onPlanOutcome?.(response);
      if (response.outcome === "planned") {
        setShowExamples(false);
        queryClient.invalidateQueries({ queryKey: ["workflows"] });
      }
    } catch (err) {
      if (controller.signal.aborted || seq !== requestSeqRef.current) return;
      const msg = err instanceof Error ? err.message : "Clarification failed.";
      if (/expired|not found|already consumed/i.test(msg)) {
        setResult(null);
        onPlanOutcome?.(null);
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
    setObjective(nextValue);
    if (errorMsg) setErrorMsg(null);
    if (inFlightClarifyRef.current || result?.outcome === "clarification_required") {
      requestSeqRef.current += 1;
      abortRef.current?.abort();
      inFlightClarifyRef.current = false;
      setIsPlanning(false);
      if (result?.outcome === "clarification_required") {
        setResult(null);
        onPlanOutcome?.(null);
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
    onPlanOutcome?.(null);
    setIsPlanning(false);
    focusComposer();
  }

  return (
    <div className="space-y-4">
      <Card className="border-[var(--wf-border)] bg-[var(--wf-surface)]">
        <CardContent className="space-y-3 p-4">
          {activeContext ? (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/70 px-3 py-2 text-xs">
              <div className="flex flex-wrap items-center gap-2 min-w-0">
                <span className="inline-flex items-center gap-1 font-medium text-[var(--wf-primary)]">
                  <GitBranch className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
                  Continuing from:
                </span>
                <span className="truncate font-medium text-[var(--wf-text)] max-w-[260px] sm:max-w-md">
                  {activeContext.objective}
                </span>
                <span className="inline-flex items-center gap-1 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-surface)] px-2 py-0.5 font-mono text-[11px] text-[var(--wf-text-muted)]">
                  <Calendar className="h-3 w-3" aria-hidden="true" />
                  {activeContext.timeLabel}
                </span>
              </div>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => {
                  setContextCleared(true);
                  setShowExamples(true);
                  setResult(null);
                }}
                className="h-7 px-2 text-xs text-[var(--wf-text-muted)] hover:text-[var(--wf-text)]"
              >
                <X className="mr-1 h-3 w-3" aria-hidden="true" />
                Clear context
              </Button>
            </div>
          ) : null}

          <form
            onSubmit={(e) => {
              e.preventDefault();
              void submitPlan(objective);
            }}
            className={
              isCanvas ? "space-y-3" : "flex flex-col gap-3 sm:flex-row sm:items-center"
            }
          >
            {isCanvas ? (
              <>
                <div className="relative">
                  <textarea
                    ref={textareaRef}
                    rows={3}
                    value={objective}
                    maxLength={MAX_OBJECTIVE_LENGTH}
                    onChange={(e) => handleObjectiveChange(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter" && !e.shiftKey) {
                        e.preventDefault();
                        if (!isPlanning && objective.trim().length >= 3) {
                          void submitPlan(objective);
                        }
                      }
                    }}
                    aria-label="Intent command bar"
                    placeholder={
                      activeContext
                        ? "Describe the next objective in this context..."
                        : "Describe what you want to accomplish..."
                    }
                    className="w-full resize-y rounded-[8px] border border-[var(--wf-input-border)] bg-[var(--wf-input-bg)] px-3.5 py-3 pr-20 text-sm text-[var(--wf-text)] placeholder:text-[var(--wf-text-muted)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--wf-focus-ring)]"
                  />
                  <div className="absolute top-2.5 right-2.5 flex items-center gap-1.5">
                    {objective ? (
                      <button
                        type="button"
                        onClick={handleClear}
                        aria-label="Clear objective"
                        className="inline-flex h-6 w-6 items-center justify-center rounded-[4px] text-[var(--wf-text-muted)] hover:bg-[var(--wf-hover)] hover:text-[var(--wf-text)]"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    ) : null}
                  </div>
                </div>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <p className="text-xs text-[var(--wf-text-muted)]">
                    Review the execution plan before any application action runs.
                  </p>
                  <div className="flex items-center gap-3">
                    <span className="font-mono text-[11px] text-[var(--wf-text-muted)]">
                      {objective.length}/{MAX_OBJECTIVE_LENGTH} · Ctrl+K
                    </span>
                    <Button
                      type="submit"
                      variant="primary"
                      className="h-10 shrink-0"
                      disabled={isPlanning || objective.trim().length < 3}
                    >
                      {isPlanning ? (
                        <>
                          <Loader2 className="h-4 w-4 animate-spin" />
                          Planning...
                        </>
                      ) : (
                        "Plan Workflow"
                      )}
                    </Button>
                  </div>
                </div>
              </>
            ) : (
              <>
                <div className="relative flex-1">
                  <Command
                    className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-[var(--wf-primary)]"
                    aria-hidden="true"
                  />
                  <Input
                    ref={inputRef}
                    value={objective}
                    maxLength={MAX_OBJECTIVE_LENGTH}
                    onChange={(e) => handleObjectiveChange(e.target.value)}
                    aria-label="Intent command bar"
                    placeholder={
                      activeContext
                        ? "What would you like to do next? (Ctrl+K)"
                        : "What would you like to accomplish? (Ctrl+K)"
                    }
                    className="h-10 pl-9 pr-20"
                  />
                  <div className="absolute top-1/2 right-2.5 flex -translate-y-1/2 items-center gap-1.5">
                    {objective ? (
                      <button
                        type="button"
                        onClick={handleClear}
                        aria-label="Clear objective"
                        className="inline-flex h-6 w-6 items-center justify-center rounded-[4px] text-[var(--wf-text-muted)] hover:bg-[var(--wf-hover)] hover:text-[var(--wf-text)]"
                      >
                        <X className="h-3.5 w-3.5" />
                      </button>
                    ) : null}
                    <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">
                      {objective.length}/{MAX_OBJECTIVE_LENGTH}
                    </span>
                  </div>
                </div>
                <Button
                  type="submit"
                  variant="primary"
                  className="h-10 shrink-0"
                  disabled={isPlanning || objective.trim().length < 3}
                >
                  {isPlanning ? (
                    <>
                      <Loader2 className="h-4 w-4 animate-spin" />
                      Planning...
                    </>
                  ) : (
                    "Plan Workflow"
                  )}
                </Button>
              </>
            )}
          </form>

          {/* Contextual Follow-Up Suggestions (when continuing from a workspace) */}
          {activeContext?.contextualSuggestions &&
          activeContext.contextualSuggestions.length > 0 ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] font-medium text-[var(--wf-text-muted)]">
                Suggested next:
              </span>
              {activeContext.contextualSuggestions.map((act) => (
                <button
                  key={act.action_key}
                  type="button"
                  disabled={isPlanning}
                  onClick={() => {
                    setObjective(act.objective_template);
                    void submitPlan(act.objective_template);
                  }}
                  title={act.description}
                  className="inline-flex items-center gap-1 rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2.5 py-1 text-left text-[11px] font-medium text-[var(--wf-text)] hover:border-[var(--wf-primary)]/40 hover:bg-[var(--wf-selected)] disabled:opacity-50"
                >
                  {act.requires_approval ? (
                    <ShieldCheck className="h-3 w-3 text-[var(--wf-warning)]" aria-hidden="true" />
                  ) : null}
                  {act.label}
                </button>
              ))}
            </div>
          ) : null}

          {/* Example Objectives */}
          {!activeContext && !hideExamples ? (
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setShowExamples((prev) => !prev)}
                className="text-[11px] font-medium text-[var(--wf-primary)] hover:underline"
              >
                {showExamples ? "Examples:" : "Show example objectives"}
              </button>
              {showExamples
                ? EXAMPLE_OBJECTIVES.map((ex) => (
                    <button
                      key={ex}
                      type="button"
                      onClick={() => {
                        setObjective(ex);
                        setErrorMsg(null);
                        inputRef.current?.focus();
                      }}
                      className="rounded-[6px] border border-[var(--wf-border)] bg-[var(--wf-bg)] px-2 py-0.5 text-left text-[11px] text-[var(--wf-text)] hover:border-[#39777D] hover:bg-[var(--wf-selected)]"
                    >
                      {ex}
                    </button>
                  ))
                : null}
            </div>
          ) : null}

          {errorMsg ? (
            <div
              role="alert"
              className="mt-3 flex items-start gap-2 rounded-[8px] border border-[var(--wf-error)]/30 bg-[var(--wf-error)]/10 px-3 py-2 text-xs text-[var(--wf-error)]"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          ) : null}
        </CardContent>
      </Card>

      {/* Discriminated Outcome Rendering */}
      {result?.outcome === "clarification_required" && result.clarification ? (
        <Card className="border-[var(--wf-info)]/35 bg-[var(--wf-surface)]">
          <CardContent className="p-5">
            <div className="flex items-start gap-3">
              <HelpCircle className="mt-0.5 h-5 w-5 shrink-0 text-[var(--wf-info)]" />
              <div className="flex-1">
                <h3 className="font-heading text-sm font-semibold text-[var(--wf-text)]">
                  Clarification Required
                </h3>
                <p className="mt-1 text-sm text-[var(--wf-text)]">{result.clarification.question}</p>
                <div className="mt-3 flex flex-wrap gap-2">
                  {result.clarification.choices.map((choice) => (
                    <Button
                      key={choice.value}
                      variant="secondary"
                      size="sm"
                      disabled={isPlanning}
                      onClick={() =>
                        void handleClarify(
                          result.clarification!.clarification_token,
                          choice.value
                        )
                      }
                    >
                      <span>{choice.label}</span>
                      {choice.description ? (
                        <span className="font-mono text-[10px] text-[var(--wf-text-muted)]">
                          ({choice.description})
                        </span>
                      ) : null}
                    </Button>
                  ))}
                </div>
              </div>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {result?.outcome === "unsupported" ? (
        <Card className="border-[var(--wf-warning)]/35 bg-[var(--wf-surface)]">
          <CardContent className="p-5">
            <div className="flex items-start gap-3">
              <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[var(--wf-warning)]" />
              <div>
                <h3 className="font-heading text-sm font-semibold text-[var(--wf-text)]">
                  Unsupported Objective
                </h3>
                <p className="mt-1 text-sm text-[var(--wf-text-muted)]">{result.message}</p>
                {result.unsupported_capabilities.length > 0 ? (
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-[var(--wf-text)]">
                    {result.unsupported_capabilities.map((cap) => (
                      <li key={cap}>{cap}</li>
                    ))}
                  </ul>
                ) : null}
              </div>
            </div>
          </CardContent>
        </Card>
      ) : null}

      {result?.outcome === "denied" ? (
        <div className="space-y-4">
          <Card className="border-[var(--wf-error)]/40 bg-[var(--wf-surface)]">
            <CardContent className="p-5">
              <div className="flex items-start gap-3">
                <ShieldAlert className="mt-0.5 h-5 w-5 shrink-0 text-[var(--wf-error)]" />
                <div>
                  <h3 className="font-heading text-sm font-semibold text-[var(--wf-error)]">
                    Permission Denied
                  </h3>
                  <p className="mt-1 text-sm text-[var(--wf-text)]">{result.message}</p>
                  {result.denied_reasons.length > 0 ? (
                    <ul className="mt-2 list-disc space-y-1 pl-5 text-xs text-[var(--wf-error)]">
                      {result.denied_reasons.map((reason) => (
                        <li key={reason}>{reason}</li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              </div>
            </CardContent>
          </Card>
          {result.plan ? (
            <WorkflowPlanPreview
              key={result.plan.workflow_id}
              plan={result.plan}
              onStateChange={onWorkflowStateChange}
            />
          ) : null}
        </div>
      ) : null}

      {result?.outcome === "planned" && result.plan ? (
        <WorkflowPlanPreview
          key={result.plan.workflow_id}
          plan={result.plan}
          onStateChange={onWorkflowStateChange}
        />
      ) : null}
    </div>
  );
}
