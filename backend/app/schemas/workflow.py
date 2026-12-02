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
    "completed",
    "failed",
    "cancelled",
    "expired",
]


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
