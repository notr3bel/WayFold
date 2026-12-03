import type { OrgRole } from "@/types/api";

export type RiskLevel = "low" | "medium" | "high";
export type WorkflowStatus =
  | "planned"
  | "awaiting_approval"
  | "running"
  | "recovering"
  | "interrupted"
  | "completed"
  | "partially_completed"
  | "failed"
  | "cancelled"
  | "rejected"
  | "expired";

export type StepStatus =
  | "pending"
  | "running"
  | "retrying"
  | "succeeded"
  | "failed"
  | "skipped"
  | "cancelled";

export type VerificationStatus = "passed" | "partial" | "failed" | "skipped";
export type ApprovalStatus = "not_required" | "pending" | "approved" | "rejected";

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
  inherited_product_ids?: string[];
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

export type ProvenanceSource = "explicit" | "inherited" | "default";

export interface ContextProvenanceItem {
  field: string;
  label: string;
  value: string;
  source: ProvenanceSource;
  source_workflow_id?: string | null;
  source_label?: string | null;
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
  approval_status?: ApprovalStatus | null;
  source_workflow_id?: string | null;
  source_workflow_objective?: string | null;
  context_provenance?: ContextProvenanceItem[];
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

export interface WorkflowStepExecutionResult {
  step_key: string;
  step_index: number;
  action_id: string;
  action_name: string;
  status: StepStatus;
  risk_level: RiskLevel;
  is_read_only: boolean;
  depends_on: string[];
  started_at: string | null;
  completed_at: string | null;
  duration_ms: number | null;
  verification_status: VerificationStatus | null;
  verification_notes: string[];
  error_code: string | null;
  error_message: string | null;
  attempt_count?: number;
  recovery_metadata?: {
    recovered?: boolean;
    retry_attempts?: number;
    fallback_used?: boolean;
    fallback_action_id?: string | null;
    simulated?: boolean;
    attempt_history?: Array<Record<string, unknown>>;
    recovery_recommendation?: string | null;
  } | null;
  output_artifact: Record<string, unknown> | null;
}

export interface WorkflowExecutionResponse {
  workflow_id: string;
  objective: string;
  status: WorkflowStatus;
  plan_version: string;
  plan_digest: string | null;
  risk_level: RiskLevel;
  requires_approval: boolean;
  approval_status: ApprovalStatus | null;
  approved_by: string | null;
  approved_at: string | null;
  execution_attempt_id: string | null;
  execution_generation?: number;
  execution_owner?: string | null;
  lease_expires_at?: string | null;
  can_resume?: boolean;
  recovery_ineligibility_reason?: string | null;
  started_at: string | null;
  completed_at: string | null;
  execution_duration_ms: number | null;
  verification_status: VerificationStatus | null;
  result_summary: string | null;
  error_code: string | null;
  error_message: string | null;
  recovery_summary?: {
    recovered?: boolean;
    recovered_failures?: number;
    retry_attempts?: number;
    fallback_count?: number;
    checkpoint_reuse_count?: number;
    simulated_fault?: Record<string, unknown> | null;
    resumed_from_checkpoint?: boolean;
  } | null;
  observability?: {
    planning_latency_ms?: number | null;
    wall_clock_execution_ms?: number;
    sum_action_durations_ms?: number;
    verification_latency_ms?: number;
    recovery_latency_ms?: number;
    retry_attempts?: number;
    fallback_attempts?: number;
    checkpoint_reuse_count?: number;
    actual_db_operations?: number;
    estimated_db_round_trips?: number;
    outcome?: string;
  } | null;
  steps: WorkflowStepExecutionResult[];
  workspace_contract: Record<string, unknown> | null;
}

export interface WorkflowApprovalResponse {
  workflow_id: string;
  status: WorkflowStatus;
  approval_status: ApprovalStatus;
  approved_by: string | null;
  approved_at: string | null;
  plan_digest: string | null;
  message: string;
}

export type LayoutSpan = "full" | "wide" | "half" | "third";

export type WorkspaceLayoutVariant =
  | "investigation"
  | "comparison"
  | "report"
  | "search"
  | "customer_analysis"
  | "product_analysis"
  | "revenue_analysis"
  | "compound_objective"
  | "general_results";

export interface WorkspaceSectionSpec {
  component_id: string;
  component_type: string;
  title: string;
  source_artifact: string;
  source_step_key: string;
  priority: number;
  layout_span: LayoutSpan;
  empty_state_message?: string | null;
  evidence_refs?: string[];
  config?: Record<string, unknown>;
}

export interface ContextualActionSpec {
  action_key: string;
  label: string;
  description: string;
  objective_template: string;
  requires_approval: boolean;
}

export interface WorkspaceCompositionContract {
  schema_version?: "1.0" | "2.0";
  artifact_type: "workspace_layout";
  workspace_id?: string | null;
  workflow_run_id?: string | null;
  workspace_type?: WorkspaceLayoutVariant;
  layout_variant?: WorkspaceLayoutVariant;
  title?: string;
  description?: string;
  normalized_time_window?: string;
  generated_at?: string | null;
  verification_status?: VerificationStatus;
  requested_output: string;
  sections?: WorkspaceSectionSpec[];
  components: WorkspaceSectionSpec[];
  contextual_actions?: ContextualActionSpec[];
  evidence_references?: string[];
  available_artifacts: string[];
}

export interface AdaptiveWorkspaceResponse {
  workflow_id: string;
  status: WorkflowStatus;
  objective: string;
  normalized_time_window: string;
  authoritative_role: OrgRole;
  risk_level: RiskLevel;
  requires_approval: boolean;
  approval_status: ApprovalStatus | null;
  verification_status: VerificationStatus | null;
  planning_latency_ms: number | null;
  execution_duration_ms: number | null;
  workspace: WorkspaceCompositionContract;
  artifacts: Record<string, Record<string, unknown>>;
  plan: WorkflowPlanDetail;
  execution: WorkflowExecutionResponse;
}

export interface WorkflowExecutionEvent {
  sequence: number;
  event_type: string;
  workflow_id: string;
  timestamp?: string;
  step_key?: string;
  action_id?: string;
  fallback_action_id?: string;
  attempt?: number;
  backoff_ms?: number;
  status?: string;
  duration_ms?: number | null;
  verification_status?: VerificationStatus | null;
  completed_steps?: number;
  total_steps?: number;
  error_code?: string | null;
  error_message?: string | null;
  execution?: WorkflowExecutionResponse;
}

export type DemoFaultScenario =
  | "transient_timeout"
  | "permanent_failure"
  | "fallback_trigger"
  | "simulated_interruption";

export interface DemoFaultConfig {
  step_key: string;
  scenario: DemoFaultScenario;
  fail_attempts?: number;
}

export interface DemoFaultCapabilities {
  enabled: boolean;
  scenarios: DemoFaultScenario[];
}

export type AuditOutcome = "success" | "failure" | "warning" | "info";

export interface AuditLogItem {
  id: string;
  organization_id: string;
  actor_user_id: string | null;
  actor_email: string | null;
  action: string;
  resource_type: string;
  resource_id: string | null;
  correlation_id: string | null;
  outcome: AuditOutcome;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface AuditLogSummary {
  total_events: number;
  success_count: number;
  failure_count: number;
  recovery_count: number;
}

export interface AuditLogListResponse {
  items: AuditLogItem[];
  total: number;
  page: number;
  page_size: number;
  summary: AuditLogSummary;
}

export interface WorkflowInsightsBucket {
  total_workflows: number;
  executed_workflows: number;
  completed_workflows: number;
  success_rate_pct: number | null;
  recovered_workflows: number;
  recovery_success_rate_pct: number | null;
  median_execution_ms: number | null;
  median_planning_ms: number | null;
  total_retry_attempts: number;
  total_checkpoint_reuses: number;
}

export interface WorkflowInsightsResponse {
  standard_workflows: WorkflowInsightsBucket;
  simulated_fault_experiments: WorkflowInsightsBucket;
  sample_window_limit?: number;
  definitions?: Record<string, string>;
}

export type StudioCapabilityDomain =
  | "Transactions"
  | "Customers"
  | "Products"
  | "Revenue analytics"
  | "Reports"
  | "Workspace composition";

export interface StudioEngineMetadata {
  registered_action_count: number;
  supported_intent_count: number;
  effective_role: string;
  max_workflow_steps: number;
  max_workflow_edges: number;
  execution_strategy: string;
  approval_controlled_count: number;
  available_action_count: number;
}

export interface StudioCapabilityItem {
  action_id: string;
  name: string;
  description: string;
  domain: StudioCapabilityDomain;
  allowed_roles: string[];
  available_for_current_role: boolean;
  restriction_reason: string | null;
  risk_level: RiskLevel;
  is_read_only: boolean;
  requires_approval: boolean;
  required_artifacts: string[];
  produced_artifacts: string[];
  supported_views: string[];
  estimated_db_round_trips: number;
  idempotent: boolean;
  retry_safe: boolean;
  max_attempts: number;
  fallback_action_id: string | null;
  execution_enabled: boolean;
}

export interface IntelligenceStudioMetadataResponse {
  engine: StudioEngineMetadata;
  capabilities: StudioCapabilityItem[];
}

export interface BenchmarkTimingMeasurement {
  ai_compile_ms: number | null;
  planner_ms: number | null;
  execution_ms: number | null;
  verification_ms: number | null;
  end_to_end_ms: number | null;
}

export interface BenchmarkOptimizationEstimate {
  original_action_count: number;
  optimized_action_count: number;
  deduplicated_actions: number;
  estimated_db_round_trip_savings: number;
  parallel_stages: number;
}

export interface BenchmarkOutcomeComparison {
  comparable_to_manual: boolean;
  matched: boolean | null;
  checked_invariants: string[];
  notes: string;
}

export interface BenchmarkReliabilityObservation {
  retry_attempts: number;
  recovered_count: number;
  fallback_activated: boolean;
  checkpoint_reused: boolean;
  duplicate_mutations: number;
  verification_status: string | null;
  recovery_duration_ms: number | null;
}

export interface BenchmarkScenarioEvidence {
  scenario_id: string;
  scenario_name: string;
  category: "workflow" | "contextual" | "recovery" | "planner_microbenchmark";
  sample_count: number;
  warmup_excluded: boolean;
  manual_interactions: number | null;
  intent_interactions: number | null;
  interaction_reduction_pct: number | null;
  manual_page_transitions: number | null;
  intent_page_transitions: number | null;
  timings: BenchmarkTimingMeasurement;
  p95_end_to_end_ms: number | null;
  optimization: BenchmarkOptimizationEstimate | null;
  outcome: BenchmarkOutcomeComparison;
  reliability: BenchmarkReliabilityObservation | null;
  notes: string;
}

export interface BenchmarkEvidenceBundle {
  schema_version: "1.0";
  benchmark_id: string;
  source_commit: string;
  generated_at_utc: string;
  execution_mode: string;
  dataset_description: string;
  measurement_units: string;
  methodology_notes: string[];
  limitations: string[];
  scenarios: BenchmarkScenarioEvidence[];
}

export interface ImpactEvidenceResponse {
  available: boolean;
  evidence: BenchmarkEvidenceBundle | null;
}
