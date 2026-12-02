import type { OrgRole } from "@/types/api";

export type RiskLevel = "low" | "medium" | "high";
export type WorkflowStatus =
  | "planned"
  | "awaiting_approval"
  | "running"
  | "completed"
  | "failed"
  | "cancelled"
  | "expired";

export interface NormalizedIntent {
  schema_version: "1.0";
  intent_type: string;
  primary_objective: string;
  sub_intents: string[];
  period_start: string;
  period_end: string;
  time_label: string;
  transaction_status: string | null;
  payment_gateway: string | null;
  payment_method: string | null;
  customer_query: string | null;
  product_query: string | null;
  product_category: string | null;
  ranking_metric: string | null;
  ranking_limit: number | null;
  include_affected_customers: boolean;
  include_root_cause_evidence: boolean;
  requested_output: string;
  report_type: string | null;
  unsupported_capabilities: string[];
}

export interface WorkflowStepPlan {
  step_key: string;
  step_index: number;
  action_id: string;
  action_name: string;
  description: string;
  parameters: Record<string, unknown>;
  depends_on: string[];
  input_artifacts: string[];
  output_artifacts: string[];
  risk_level: RiskLevel;
  is_read_only: boolean;
  planning_status: "ready" | "blocked_by_policy";
}

export interface WorkflowCostEstimate {
  estimated_db_round_trips: number;
  original_action_count: number;
  optimized_action_count: number;
  eliminated_redundant_actions: number;
  parallel_groups_count: number;
}

export interface PlanningDiagnostics {
  compiler_latency_ms: number;
  planner_latency_ms: number;
  total_latency_ms: number;
  provider_calls: number;
  provider_model: string | null;
  input_tokens: number | null;
  output_tokens: number | null;
  optimization_notes: string[];
}

export interface WorkflowPlanDetail {
  workflow_id: string;
  plan_version: string;
  status: WorkflowStatus;
  objective: string;
  normalized_intent: NormalizedIntent;
  organization_id: string;
  initiated_by: string | null;
  authoritative_role: OrgRole;
  risk_level: RiskLevel;
  permission_outcome: "allowed" | "denied";
  requires_approval: boolean;
  steps: WorkflowStepPlan[];
  parallel_groups: string[][];
  cost_estimate: WorkflowCostEstimate;
  presentation_views: string[];
  diagnostics: PlanningDiagnostics;
  created_at: string;
}

export interface ClarificationChoice {
  value: string;
  label: string;
  description?: string | null;
}

export interface ClarificationRequiredPayload {
  clarification_token: string;
  missing_field: string;
  question: string;
  choices: ClarificationChoice[];
  original_objective: string;
}

export interface IntentPlanResponse {
  outcome: "planned" | "clarification_required" | "unsupported" | "denied";
  message: string;
  plan: WorkflowPlanDetail | null;
  clarification: ClarificationRequiredPayload | null;
  unsupported_capabilities: string[];
  denied_reasons: string[];
}

export interface WorkflowListItem {
  id: string;
  intent_text: string;
  status: WorkflowStatus;
  plan_version: string;
  risk_level: RiskLevel;
  action_count: number;
  planning_latency_ms: number | null;
  provider_model: string | null;
  initiated_by: string | null;
  initiator_email: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkflowCancelResponse {
  id: string;
  status: WorkflowStatus;
  message: string;
}
