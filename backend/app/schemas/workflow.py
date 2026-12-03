from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from app.core.security import OrgRole
from app.schemas.intent import ClarificationRequiredPayload, NormalizedIntent
from pydantic import BaseModel, ConfigDict, Field

RiskLevel = Literal["low", "medium", "high"]
WorkflowStatus = Literal[
    "planned",
    "awaiting_approval",
    "running",
    "recovering",
    "interrupted",
    "completed",
    "partially_completed",
    "failed",
    "cancelled",
    "rejected",
    "expired",
]
StepStatus = Literal[
    "pending",
    "running",
    "retrying",
    "succeeded",
    "failed",
    "skipped",
    "cancelled",
]
DemoFaultScenario = Literal[
    "transient_timeout",
    "permanent_failure",
    "fallback_trigger",
    "simulated_interruption",
]
VerificationStatus = Literal["passed", "partial", "failed", "skipped"]
ApprovalStatus = Literal["not_required", "pending", "approved", "rejected"]


class ActionDefinitionSchema(BaseModel):
    action_id: str
    name: str
    description: str
    allowed_roles: list[OrgRole]
    risk_level: RiskLevel
    is_read_only: bool
    required_artifacts: list[str]
    produced_artifacts: list[str]
    execution_enabled: bool
    estimated_db_round_trips: int
    supported_views: list[str]


class WorkflowStepPlan(BaseModel):
    step_key: str
    step_index: int
    action_id: str
    action_name: str
    description: str
    parameters: dict[str, Any]
    depends_on: list[str]
    input_artifacts: list[str]
    output_artifacts: list[str]
    risk_level: RiskLevel
    is_read_only: bool
    planning_status: Literal["ready", "blocked_by_policy"] = "ready"


class WorkflowCostEstimate(BaseModel):
    estimated_db_round_trips: int
    original_action_count: int
    optimized_action_count: int
    eliminated_redundant_actions: int
    parallel_groups_count: int


class PlanningDiagnostics(BaseModel):
    compiler_latency_ms: int
    planner_latency_ms: int
    total_latency_ms: int
    provider_calls: int
    provider_model: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    optimization_notes: list[str] = Field(default_factory=list)


class ContextProvenanceItem(BaseModel):
    field: str
    label: str
    value: str
    source: Literal["explicit", "inherited", "default"]
    source_workflow_id: UUID | None = None
    source_label: str | None = None


class WorkflowPlanDetail(BaseModel):
    workflow_id: UUID
    plan_version: str
    status: WorkflowStatus
    objective: str
    normalized_intent: NormalizedIntent
    organization_id: UUID
    initiated_by: UUID | None
    authoritative_role: OrgRole
    risk_level: RiskLevel
    permission_outcome: Literal["allowed", "denied"]
    requires_approval: bool
    approval_status: ApprovalStatus | None = None
    source_workflow_id: UUID | None = None
    source_workflow_objective: str | None = None
    context_provenance: list[ContextProvenanceItem] = Field(default_factory=list)
    steps: list[WorkflowStepPlan]
    parallel_groups: list[list[str]]
    cost_estimate: WorkflowCostEstimate
    presentation_views: list[str]
    diagnostics: PlanningDiagnostics
    created_at: datetime


class IntentPlanResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    outcome: Literal["planned", "clarification_required", "unsupported", "denied"]
    message: str
    plan: WorkflowPlanDetail | None = None
    clarification: ClarificationRequiredPayload | None = None
    unsupported_capabilities: list[str] = Field(default_factory=list)
    denied_reasons: list[str] = Field(default_factory=list)


class WorkflowListItem(BaseModel):
    id: UUID
    intent_text: str
    status: WorkflowStatus
    plan_version: str
    risk_level: RiskLevel
    action_count: int
    planning_latency_ms: int | None
    provider_model: str | None
    initiated_by: UUID | None
    initiator_email: str | None = None
    created_at: datetime
    updated_at: datetime


class WorkflowCancelResponse(BaseModel):
    id: UUID
    status: WorkflowStatus
    message: str


class DemoFaultConfigRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    step_key: str = Field(..., min_length=1, max_length=64)
    scenario: DemoFaultScenario
    fail_attempts: int = Field(default=1, ge=1, le=3)


class ExecuteWorkflowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    idempotency_key: str | None = Field(default=None, max_length=128)
    demo_fault_injection: DemoFaultConfigRequest | None = None


class ApproveWorkflowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_digest: str | None = Field(default=None, max_length=64)
    note: str | None = Field(default=None, max_length=300)


class RejectWorkflowRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str | None = Field(default=None, max_length=300)


class WorkflowStepExecutionResult(BaseModel):
    step_key: str
    step_index: int
    action_id: str
    action_name: str
    status: StepStatus
    risk_level: RiskLevel
    is_read_only: bool
    depends_on: list[str] = Field(default_factory=list)
    started_at: datetime | None = None
    completed_at: datetime | None = None
    duration_ms: int | None = None
    verification_status: VerificationStatus | None = None
    verification_notes: list[str] = Field(default_factory=list)
    error_code: str | None = None
    error_message: str | None = None
    attempt_count: int = 0
    recovery_metadata: dict[str, Any] | None = None
    output_artifact: dict[str, Any] | None = None


class WorkflowExecutionResponse(BaseModel):
    workflow_id: UUID
    objective: str
    status: WorkflowStatus
    plan_version: str
    plan_digest: str | None = None
    risk_level: RiskLevel
    requires_approval: bool
    approval_status: ApprovalStatus | None = None
    approved_by: UUID | None = None
    approved_at: datetime | None = None
    execution_attempt_id: UUID | None = None
    execution_generation: int = 0
    execution_owner: str | None = None
    lease_expires_at: datetime | None = None
    can_resume: bool = False
    recovery_ineligibility_reason: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    execution_duration_ms: int | None = None
    verification_status: VerificationStatus | None = None
    result_summary: str | None = None
    error_code: str | None = None
    error_message: str | None = None
    recovery_summary: dict[str, Any] | None = None
    observability: dict[str, Any] | None = None
    steps: list[WorkflowStepExecutionResult] = Field(default_factory=list)
    workspace_contract: dict[str, Any] | None = None


class WorkflowApprovalResponse(BaseModel):
    workflow_id: UUID
    status: WorkflowStatus
    approval_status: ApprovalStatus
    approved_by: UUID | None = None
    approved_at: datetime | None = None
    plan_digest: str | None = None
    message: str


class AdaptiveWorkspaceResponse(BaseModel):
    workflow_id: UUID
    status: WorkflowStatus
    objective: str
    normalized_time_window: str
    authoritative_role: OrgRole
    risk_level: RiskLevel
    requires_approval: bool
    approval_status: ApprovalStatus | None = None
    verification_status: VerificationStatus | None = None
    planning_latency_ms: int | None = None
    execution_duration_ms: int | None = None
    workspace: dict[str, Any]
    artifacts: dict[str, dict[str, Any]]
    plan: WorkflowPlanDetail
    execution: WorkflowExecutionResponse


StudioCapabilityDomain = Literal[
    "Transactions",
    "Customers",
    "Products",
    "Revenue analytics",
    "Reports",
    "Workspace composition",
]


class StudioEngineMetadata(BaseModel):
    registered_action_count: int
    supported_intent_count: int
    effective_role: OrgRole
    max_workflow_steps: int
    max_workflow_edges: int
    execution_strategy: str
    approval_controlled_count: int
    available_action_count: int


class StudioCapabilityItem(BaseModel):
    action_id: str
    name: str
    description: str
    domain: StudioCapabilityDomain
    allowed_roles: list[OrgRole]
    available_for_current_role: bool
    restriction_reason: str | None = None
    risk_level: RiskLevel
    is_read_only: bool
    requires_approval: bool
    required_artifacts: list[str]
    produced_artifacts: list[str]
    supported_views: list[str]
    estimated_db_round_trips: int
    idempotent: bool
    retry_safe: bool
    max_attempts: int
    fallback_action_id: str | None = None
    execution_enabled: bool


class IntelligenceStudioMetadataResponse(BaseModel):
    engine: StudioEngineMetadata
    capabilities: list[StudioCapabilityItem]
