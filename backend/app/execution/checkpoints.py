import hashlib
import json
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.models.operations import WorkflowStep
from app.schemas.artifacts import (
    AffectedCustomersResult,
    CsvExportResult,
    CustomerActivityResult,
    CustomerDetailResult,
    CustomerQueryResult,
    FailureAnalysisResult,
    GatewayComparisonResult,
    ProductComparisonResult,
    ProductQueryResult,
    ProductRankingResult,
    ReportResult,
    RevenueSummaryResult,
    RevenueTrendResult,
    TransactionDetailResult,
    TransactionQueryResult,
    WorkspaceCompositionResult,
)
from app.schemas.workflow import WorkflowStepPlan
from app.workflows.definitions import ActionDefinition
from pydantic import BaseModel

ARTIFACT_MODELS_BY_TYPE: dict[str, type[BaseModel]] = {
    "transaction_set": TransactionQueryResult,
    "transaction_detail": TransactionDetailResult,
    "failure_analysis": FailureAnalysisResult,
    "gateway_comparison": GatewayComparisonResult,
    "affected_customers": AffectedCustomersResult,
    "customer_set": CustomerQueryResult,
    "customer_detail": CustomerDetailResult,
    "customer_activity": CustomerActivityResult,
    "product_set": ProductQueryResult,
    "product_ranking": ProductRankingResult,
    "product_comparison": ProductComparisonResult,
    "revenue_summary": RevenueSummaryResult,
    "revenue_trend": RevenueTrendResult,
    "report_record": ReportResult,
    "csv_export": CsvExportResult,
    "workspace_layout": WorkspaceCompositionResult,
}


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def compute_params_digest(parameters: dict[str, Any]) -> str:
    """Compute canonical SHA-256 hex digest for step parameters."""
    canonical = json.dumps(parameters, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def validate_checkpoint_artifact(
    output_json: dict[str, Any],
    expected_artifact_types: tuple[str, ...],
) -> BaseModel | None:
    """Validate persisted checkpoint JSON against the expected typed artifact model."""
    artifact_type = output_json.get("artifact_type")
    if not isinstance(artifact_type, str):
        return None
    if expected_artifact_types and artifact_type not in expected_artifact_types:
        return None
    model_cls = ARTIFACT_MODELS_BY_TYPE.get(artifact_type)
    if model_cls is None:
        return None
    try:
        return model_cls.model_validate(output_json)
    except Exception:
        return None


def is_checkpoint_reusable(
    orm_step: WorkflowStep | None,
    step_plan: WorkflowStepPlan,
    *,
    action: ActionDefinition,
    workflow_id: UUID,
    organization_id: UUID,
    now: datetime,
    default_freshness_seconds: int,
) -> tuple[bool, BaseModel | None, str]:
    """Determine whether a persisted step checkpoint can be safely reused."""
    if orm_step is None:
        return False, None, "missing_step_record"
    if orm_step.workflow_run_id != workflow_id or orm_step.organization_id != organization_id:
        return False, None, "tenant_or_workflow_mismatch"
    if orm_step.status != "succeeded":
        return False, None, f"step_status_{orm_step.status}"
    if orm_step.verification_status != "passed":
        return False, None, f"verification_{orm_step.verification_status}"
    if orm_step.action_name != step_plan.action_id:
        return False, None, "action_mismatch"
    if orm_step.output_json is None:
        return False, None, "missing_output_json"

    expected_digest = compute_params_digest(step_plan.parameters)
    if orm_step.params_digest is not None and orm_step.params_digest != expected_digest:
        return False, None, "params_digest_mismatch"

    # Verified committed mutations are always reused to prevent duplicate side effects.
    if action.is_read_only:
        freshness_window = min(default_freshness_seconds, action.checkpoint_freshness_seconds)
        if orm_step.completed_at is None:
            return False, None, "missing_completion_timestamp"
        age_seconds = (_as_utc(now) - _as_utc(orm_step.completed_at)).total_seconds()
        if age_seconds > freshness_window:
            return False, None, "checkpoint_stale"

    artifact = validate_checkpoint_artifact(orm_step.output_json, action.produced_artifacts)
    if artifact is None:
        return False, None, "artifact_schema_invalid"

    return True, artifact, "valid_checkpoint"
