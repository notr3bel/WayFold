"use client";

import {
  ArrowDown,
  BrainCircuit,
  CheckCircle2,
  Cpu,
  GitBranch,
  LayoutGrid,
  ShieldCheck,
  Terminal,
} from "lucide-react";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { StudioEngineMetadata } from "@/types/intent";

interface LifecycleStage {
  step: number;
  title: string;
  description: string;
  responsibility: string;
  mechanism: string;
  constraint: string;
  Icon: typeof Terminal;
}

const LIFECYCLE_STAGES: LifecycleStage[] = [
  {
    step: 1,
    title: "Human Objective",
    description: "User expresses an operational goal in natural language via the command bar or Studio playground.",
    responsibility: "Capture bounded intent input without exposing direct SQL or arbitrary tool invocation.",
    mechanism: "IntentCommandBar -> POST /api/v1/intents/plan (rate-limited, authenticated).",
    constraint: "Max 500 characters; prompt-injection patterns rejected before compilation.",
    Icon: Terminal,
  },
  {
    step: 2,
    title: "Structured Intent Compilation",
    description: "Translates natural language into a strongly typed IntentType, time window, filters, and parameters.",
    responsibility: "Produce deterministic structured intent or trigger clarification / unsupported outcome.",
    mechanism: "IntentCompiler + GeminiIntentProvider + IntentNormalizer (relative dates -> UTC bounds).",
    constraint: "No raw model reasoning or provider credentials leave the backend.",
    Icon: BrainCircuit,
  },
  {
    step: 3,
    title: "Dependency-Aware Workflow Planning",
    description: "Constructs an acyclic execution DAG from registered capabilities, deduplicating shared steps.",
    responsibility: "Order steps into topological parallelizable waves and estimate DB round trips.",
    mechanism: "DeterministicWorkflowPlanner + ActionRegistry (15 registered ActionDefinitions).",
    constraint: "Bounded workflow size (max steps & edges) with cycle and artifact-contract validation.",
    Icon: GitBranch,
  },
  {
    step: 4,
    title: "Permission & Policy Validation",
    description: "Evaluates every planned action against the caller's authoritative organization role.",
    responsibility: "Fail closed on unauthorized roles and flag non-read-only mutations for human approval.",
    mechanism: "PolicyEngine.evaluate_plan (server-side RBAC + plan_digest binding).",
    constraint: "Frontend cannot override role checks or bypass awaiting_approval gates.",
    Icon: ShieldCheck,
  },
  {
    step: 5,
    title: "Deterministic Execution",
    description: "Executes approved steps in topological waves with SSE progress streaming and lease fencing.",
    responsibility: "Run allowlisted Python action handlers with bounded retries and registered fallbacks.",
    mechanism: "WorkflowExecutor + ACTION_HANDLERS + wayfold_runtime role + PostgreSQL RLS.",
    constraint: "Least-privilege DB role; idempotency keys prevent duplicate mutations.",
    Icon: Cpu,
  },
  {
    step: 6,
    title: "Outcome Verification",
    description: "Validates each step's produced artifact against schema invariants and tenant boundaries.",
    responsibility: "Record verification_status (passed, partial, failed, skipped) and append audit logs.",
    mechanism: "verify_step_outcome + append-only AuditLog persistence.",
    constraint: "Successful fallback execution preserves honest LOW confidence when event evidence is absent.",
    Icon: CheckCircle2,
  },
  {
    step: 7,
    title: "Adaptive Workspace Composition",
    description: "Binds verified workflow artifacts into a goal-specific operational interface.",
    responsibility: "Render KPI cards, failure evidence, charts, comparisons, or CSV export controls.",
    mechanism: "compose_workspace_contract -> AdaptiveWorkspaceView + ComponentRegistry.",
    constraint: "Only verified, tenant-scoped artifacts are rendered; CSV cells are formula-sanitized.",
    Icon: LayoutGrid,
  },
];

export function EngineOverviewTab({ engine }: { engine: StudioEngineMetadata }) {
  const metrics = [
    {
      label: "Registered Actions",
      value: String(engine.registered_action_count),
      detail: `${engine.available_action_count} permitted for ${engine.effective_role}`,
    },
    {
      label: "Supported Intents",
      value: String(engine.supported_intent_count),
      detail: "Plus clarification & unsupported guards",
    },
    {
      label: "Effective Role",
      value: engine.effective_role,
      detail: "Backend-verified RBAC context",
      mono: true,
    },
    {
      label: "Max Workflow Size",
      value: `${engine.max_workflow_steps} steps / ${engine.max_workflow_edges} edges`,
      detail: "Planner DAG bounds",
    },
    {
      label: "Approval-Controlled",
      value: String(engine.approval_controlled_count),
      detail: "Non-read-only mutation capability",
    },
    {
      label: "Execution Strategy",
      value: "Topological DAG",
      detail: engine.execution_strategy,
    },
  ];

  return (
    <div className="space-y-6">
      <section aria-labelledby="engine-metadata-heading" className="space-y-3">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2
            id="engine-metadata-heading"
            className="font-heading text-sm font-semibold text-[var(--wf-text)]"
          >
            Registry &amp; Policy Metadata
          </h2>
          <span className="text-xs text-[var(--wf-text-muted)]">
            Live values from ActionRegistry, IntentType, and runtime policy configuration
          </span>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {metrics.map((m) => (
            <Card key={m.label}>
              <CardContent className="p-4">
                <p className="text-[11px] font-medium uppercase tracking-wide text-[var(--wf-text-muted)]">
                  {m.label}
                </p>
                <p
                  className={
                    m.mono
                      ? "mt-1 font-mono text-lg font-semibold text-[var(--wf-primary)]"
                      : "mt-1 font-heading text-lg font-semibold text-[var(--wf-text)]"
                  }
                >
                  {m.value}
                </p>
                <p className="mt-1 text-xs text-[var(--wf-text-secondary)]">{m.detail}</p>
              </CardContent>
            </Card>
          ))}
        </div>
      </section>

      <section aria-labelledby="lifecycle-heading" className="space-y-3">
        <div>
          <h2
            id="lifecycle-heading"
            className="font-heading text-sm font-semibold text-[var(--wf-text)]"
          >
            Objective-to-Execution Architecture
          </h2>
          <p className="mt-0.5 text-xs text-[var(--wf-text-secondary)]">
            Architecture documentation of Wayfold&apos;s deterministic pipeline (distinct from live
            workflow telemetry).
          </p>
        </div>

        <div className="space-y-2.5">
          {LIFECYCLE_STAGES.map((stage, idx) => {
            const Icon = stage.Icon;
            return (
              <div key={stage.step} className="space-y-2.5">
                <Card>
                  <CardHeader className="pb-2">
                    <div className="flex items-center gap-2.5">
                      <span className="inline-flex h-6 w-6 shrink-0 items-center justify-center rounded-[6px] bg-[var(--wf-selected)] font-mono text-xs font-semibold text-[var(--wf-primary)]">
                        {stage.step}
                      </span>
                      <Icon className="h-4 w-4 text-[var(--wf-primary)]" aria-hidden="true" />
                      <CardTitle className="text-sm">{stage.title}</CardTitle>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-2.5 pt-2 text-xs">
                    <p className="text-[var(--wf-text-secondary)]">{stage.description}</p>
                    <div className="grid grid-cols-1 gap-2 rounded-[8px] border border-[var(--wf-border)] bg-[var(--wf-bg)]/60 p-3 md:grid-cols-3">
                      <div>
                        <p className="font-medium text-[var(--wf-text-muted)]">Responsibility</p>
                        <p className="mt-0.5 text-[var(--wf-text)]">{stage.responsibility}</p>
                      </div>
                      <div>
                        <p className="font-medium text-[var(--wf-text-muted)]">Mechanism</p>
                        <p className="mt-0.5 font-mono text-[11px] text-[var(--wf-text)]">
                          {stage.mechanism}
                        </p>
                      </div>
                      <div>
                        <p className="font-medium text-[var(--wf-text-muted)]">
                          Security / Reliability
                        </p>
                        <p className="mt-0.5 text-[var(--wf-text)]">{stage.constraint}</p>
                      </div>
                    </div>
                  </CardContent>
                </Card>
                {idx < LIFECYCLE_STAGES.length - 1 ? (
                  <div className="flex justify-center" aria-hidden="true">
                    <ArrowDown className="h-4 w-4 text-[var(--wf-connector)]" />
                  </div>
                ) : null}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
