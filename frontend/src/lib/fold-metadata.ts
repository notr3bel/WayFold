/**
 * Static public metadata for Wayfold's landing experience ("The Fold").
 *
 * All metrics below are sourced from the checked-in controlled benchmark
 * evidence (`docs/benchmarks/impact_evidence.json`, benchmark_id:
 * `impact-20261203T111439Z`) and the backend capability registry.
 * No authenticated API calls or private tenant telemetry are used.
 */

export const FOLD_PROJECT_META = {
  name: "Wayfold",
  tagline: "A shorter way to everything.",
  supportingTagline: "Express your goal. Let the web find the way.",
  hackathon: "SpectoV SNH26",
  track: "Web Development",
  projectId: "SNH-WD-05",
  githubUrl: "https://github.com/notr3bel/WayFold",
  benchmarkEvidenceUrl:
    "https://github.com/notr3bel/WayFold/blob/main/docs/benchmarks/impact_evidence.json",
  readmeUrl: "https://github.com/notr3bel/WayFold/blob/main/README.md",
} as const;

export interface EvidenceMetric {
  id: string;
  value: string;
  label: string;
  detail: string;
}

export const ENGINEERING_EVIDENCE_METRICS: EvidenceMetric[] = [
  {
    id: "interaction-reduction",
    value: "40%",
    label: "Average Interaction Reduction",
    detail:
      "Measured discrete UI actions across 3 comparable controlled scenarios (not human productivity or execution latency).",
  },
  {
    id: "registered-actions",
    value: "17",
    label: "Registered Action Handlers",
    detail: "16 user-facing application actions plus 1 internal fallback handler.",
  },
  {
    id: "supported-intents",
    value: "15",
    label: "Supported Executable Intents",
    detail: "Typed domain & compound intents (excludes clarification and unsupported guard values).",
  },
  {
    id: "outcomes-matched",
    value: "3 / 3",
    label: "Comparable Outcomes Matched",
    detail: "Verified deterministic equivalence across all 3 comparable manual-vs-intent scenarios.",
  },
];

export interface BenchmarkComparisonRow {
  id: string;
  scenario: string;
  manualInteractions: number;
  intentInteractions: number;
  reductionPct: string;
  note: string;
}

export const CONTROLLED_BENCHMARK_COMPARISONS: BenchmarkComparisonRow[] = [
  {
    id: "product-comparison",
    scenario: "Product comparison",
    manualInteractions: 6,
    intentInteractions: 3,
    reductionPct: "50%",
    note: "Top-3 revenue comparison with chart and comparative table.",
  },
  {
    id: "revenue-report",
    scenario: "Approval-controlled revenue report",
    manualInteractions: 5,
    intentInteractions: 4,
    reductionPct: "20%",
    note: "Includes mandatory human approval confirmation before execution.",
  },
  {
    id: "contextual-continuation",
    scenario: "Contextual continuation",
    manualInteractions: 8,
    intentInteractions: 4,
    reductionPct: "50%",
    note: "Follow-up query inheriting prior product selection and time context.",
  },
];

export const BENCHMARK_SUMMARY = {
  meanReductionPct: "40%",
  aggregateManual: 19,
  aggregateIntent: 11,
  comparableMatched: "3/3",
  executionMode: "isolated-sqlite-deterministic",
} as const;

export interface EngineStage {
  step: string;
  name: string;
  summary: string;
  detail: string;
}

export const WAYFOLD_ENGINE_STAGES: EngineStage[] = [
  {
    step: "01",
    name: "Understand",
    summary: "Gemini-assisted structured intent compilation",
    detail:
      "Translates natural-language objectives into a strictly typed CompiledIntent schema. Gemini never issues SQL or executes tools.",
  },
  {
    step: "02",
    name: "Normalize",
    summary: "Validate parameters, dates & contextual references",
    detail:
      "Resolves relative time expressions into explicit UTC bounds and binds contextual follow-ups to verified prior workflow entities.",
  },
  {
    step: "03",
    name: "Plan",
    summary: "Deterministic DAG construction & optimization",
    detail:
      "Builds an acyclic dependency graph from registered capabilities, deduplicating shared reads and grouping parallel execution waves.",
  },
  {
    step: "04",
    name: "Authorize",
    summary: "Backend permissions & required approval gates",
    detail:
      "Evaluates every step against the caller's authoritative organization role and holds supported mutations in awaiting_approval.",
  },
  {
    step: "05",
    name: "Execute",
    summary: "Registered application actions with bounded recovery",
    detail:
      "Runs allowlisted Python handlers under a least-privilege database role with lease fencing, bounded retries, and registered fallbacks.",
  },
  {
    step: "06",
    name: "Verify",
    summary: "Validate results & compose an adaptive workspace",
    detail:
      "Checks step artifacts against schema invariants and assembles a goal-specific workspace from 24 allowlisted component types.",
  },
  {
    step: "07",
    name: "Record",
    summary: "Persist workflow & audit evidence",
    detail:
      "Stores workflow state, step provenance, and append-only audit records scoped strictly by organization_id.",
  },
];

export const TRUST_MECHANISMS: Array<{ title: string; description: string }> = [
  {
    title: "Supabase authentication",
    description:
      "Verified JWT and JWKS validation on protected backend routes with fail-closed session enforcement.",
  },
  {
    title: "Backend-verified RBAC",
    description:
      "Authoritative ADMIN and VIEWER organization roles enforced on the server before planning or execution.",
  },
  {
    title: "PostgreSQL row-level security",
    description:
      "Database-level tenant isolation policies scoping operational records to the authenticated organization.",
  },
  {
    title: "Least-privilege runtime role",
    description:
      "Application queries run under a dedicated non-superuser runtime database role without bypass privileges.",
  },
  {
    title: "Allowlisted application actions",
    description:
      "Only 17 registered, parameterized Python handlers can execute; arbitrary SQL or shell execution is never permitted.",
  },
  {
    title: "Human approval for mutations",
    description:
      "Supported non-read-only workflows require explicit human confirmation bound to a SHA-256 plan digest.",
  },
  {
    title: "Bounded retries & fallbacks",
    description:
      "Transient failures retry within strict bounds and degrade cleanly to registered fallback handlers when available.",
  },
  {
    title: "Checkpoint-based recovery",
    description:
      "Persisted step checkpoints and execution leases support resumable recovery without duplicate side effects.",
  },
  {
    title: "Verified execution outcomes",
    description:
      "Every step records explicit verification status (passed, partial, failed, or skipped) alongside data provenance.",
  },
  {
    title: "Append-only audit records",
    description:
      "Planning, denials, approvals, execution claims, recovery events, and exports are persisted in an audit trail.",
  },
];
