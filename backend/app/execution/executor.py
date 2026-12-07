import asyncio
import contextlib
import heapq
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthorizationError, NotFoundError
from app.core.logging import get_logger
from app.core.security import CurrentContext, OrgRole
from app.db.base import utc_now
from app.db.session import get_session_factory, set_rls_tenant_context
from app.execution.checkpoints import compute_params_digest, is_checkpoint_reusable
from app.execution.context import ActionExecutionContext
from app.execution.errors import (
    ActionExecutionError,
    ApprovalRequiredError,
    ExecutionConflictError,
    PlanIntegrityError,
    VerificationFailedError,
    WorkflowExpiredError,
)
from app.execution.execution_claims import (
    ExecutionClaim,
    claim_workflow_execution,
    is_lease_expired,
    renew_execution_lease,
    verify_claim_ownership,
)
from app.execution.execution_metrics import build_observability_summary
from app.execution.export_contract import normalize_export_artifact
from app.execution.failure_classifier import ClassifiedFailure, classify_exception
from app.execution.handlers import ACTION_HANDLERS, ActionHandler
from app.execution.integrity import compute_plan_digest
from app.execution.recovery_policies import (
    TERMINAL_WORKFLOW_STATUSES,
    JitterFn,
    RetryPolicy,
    SleepFn,
    async_sleep,
    compute_backoff_seconds,
    default_jitter,
    evaluate_recovery_eligibility,
    should_retry,
    validate_workflow_transition,
)
from app.execution.verifier import verify_action_output
from app.execution.workspace_composer import compose_workspace_contract
from app.models.operations import AuditLog, WorkflowRun, WorkflowStep
from app.models.organization import Organization
from app.schemas.workflow import (
    AdaptiveWorkspaceResponse,
    ApprovalStatus,
    DemoFaultConfigRequest,
    VerificationStatus,
    WorkflowApprovalResponse,
    WorkflowExecutionResponse,
    WorkflowPlanDetail,
    WorkflowStatus,
    WorkflowStepExecutionResult,
    WorkflowStepPlan,
)
from app.workflows.graph import GraphValidationError, validate_and_toposort
from app.workflows.registry import DEFAULT_ACTION_REGISTRY, ActionRegistry
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from sqlalchemy.orm import selectinload

logger = get_logger("wayfold.execution")


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


@dataclass(slots=True)
class _StepOutcome:
    step_key: str
    status: str  # succeeded | failed
    started_at: datetime
    completed_at: datetime
    duration_ms: int
    verification_status: str
    verification_notes: list[str]
    artifact: BaseModel | None = None
    output_keys: tuple[str, ...] = ()
    error_code: str | None = None
    error_message: str | None = None
    attempt_count: int = 1
    retry_attempts: int = 0
    fallback_used: bool = False
    fallback_action_id: str | None = None
    checkpoint_reused: bool = False
    recovery_metadata: dict[str, Any] | None = None
    db_operations_estimate: int = 0
    verification_ms: int = 0


class WorkflowExecutor:
    """Deterministic DAG workflow execution engine with bounded concurrency and verification."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
        registry: ActionRegistry = DEFAULT_ACTION_REGISTRY,
        handlers: dict[str, ActionHandler] | None = None,
        settings: Settings | None = None,
        sleep_fn: SleepFn = async_sleep,
        jitter_fn: JitterFn = default_jitter,
        clock_fn: Callable[[], float] = time.monotonic,
        owner_id: str | None = None,
    ) -> None:
        self.session = session
        self.session_factory = session_factory or get_session_factory()
        self.registry = registry
        self.handlers = handlers if handlers is not None else ACTION_HANDLERS
        self.settings = settings or get_settings()
        self.sleep_fn = sleep_fn
        self.jitter_fn = jitter_fn
        self.clock_fn = clock_fn
        self.owner_id = owner_id or f"api-{uuid4().hex[:12]}"

    async def _load_run(self, ctx: CurrentContext, workflow_id: UUID) -> WorkflowRun:
        # Ensure transaction-local RLS GUCs are active even after a prior commit/rollback
        await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)
        stmt = (
            select(WorkflowRun)
            .options(selectinload(WorkflowRun.steps))
            .where(
                WorkflowRun.organization_id == ctx.organization_id,
                WorkflowRun.id == workflow_id,
            )
        )
        run = (await self.session.execute(stmt)).scalar_one_or_none()
        if run is None or run.plan_json is None:
            raise NotFoundError("Workflow plan")
        if ctx.role == OrgRole.VIEWER and run.initiated_by != ctx.user_id:
            raise NotFoundError("Workflow plan")
        return run

    async def _audit(
        self,
        ctx: CurrentContext,
        *,
        action: str,
        workflow_id: UUID,
        correlation_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.session.add(
            AuditLog(
                organization_id=ctx.organization_id,
                actor_user_id=ctx.user_id,
                action=action,
                resource_type="workflow_run",
                resource_id=str(workflow_id),
                correlation_id=correlation_id,
                metadata_json=metadata,
            )
        )
        await self.session.flush()

    def _validate_plan_integrity(self, ctx: CurrentContext, run: WorkflowRun) -> WorkflowPlanDetail:
        try:
            detail = WorkflowPlanDetail.model_validate(run.plan_json)
        except Exception as exc:
            raise PlanIntegrityError("Persisted workflow plan failed schema validation.") from exc

        if (
            detail.organization_id != ctx.organization_id
            or run.organization_id != ctx.organization_id
        ):
            raise PlanIntegrityError("Workflow organization mismatch.")
        if detail.plan_version != run.plan_version:
            raise PlanIntegrityError("Workflow plan version mismatch.")
        if run.plan_digest is not None:
            expected_digest = compute_plan_digest(detail)
            if run.plan_digest != expected_digest:
                raise PlanIntegrityError(
                    "Workflow plan digest mismatch; plan may have been tampered."
                )
        if len(detail.steps) != run.action_count:
            raise PlanIntegrityError("Workflow step count mismatch.")

        try:
            validate_and_toposort(
                detail.steps,
                self.registry,
                max_steps=self.settings.WORKFLOW_MAX_STEPS,
                max_edges=self.settings.WORKFLOW_MAX_EDGES,
            )
        except GraphValidationError as exc:
            raise PlanIntegrityError(f"Workflow graph integrity invalid: {exc}") from exc

        for step in detail.steps:
            action = self.registry.get(step.action_id)
            if action is None or not action.execution_enabled:
                raise PlanIntegrityError(f"Action '{step.action_id}' is not enabled for execution.")
            if step.action_id not in self.handlers:
                raise PlanIntegrityError(f"No handler registered for action '{step.action_id}'.")

        return detail

    def _authorize_execution(self, ctx: CurrentContext, detail: WorkflowPlanDetail) -> None:
        for step in detail.steps:
            action = self.registry.require(step.action_id)
            if ctx.role not in action.allowed_roles:
                raise AuthorizationError(
                    f"Role '{ctx.role.value}' is not authorized to execute '{step.action_id}'."
                )

    async def approve_workflow(
        self,
        ctx: CurrentContext,
        workflow_id: UUID,
        *,
        expected_digest: str | None = None,
        note: str | None = None,
        correlation_id: str | None = None,
    ) -> WorkflowApprovalResponse:
        run = await self._load_run(ctx, workflow_id)
        if run.status in (
            "running",
            "completed",
            "partially_completed",
            "failed",
            "cancelled",
            "expired",
        ):
            raise ExecutionConflictError(f"Workflow in status '{run.status}' cannot be approved.")
        if run.approval_status == "approved":
            raise ExecutionConflictError("Workflow plan has already been approved.")
        if run.expires_at is not None and _as_utc(run.expires_at) < utc_now():
            run.status = "expired"
            await self.session.flush()
            raise WorkflowExpiredError()

        detail = self._validate_plan_integrity(ctx, run)
        if expected_digest and run.plan_digest and expected_digest != run.plan_digest:
            raise PlanIntegrityError("Approval digest does not match persisted workflow plan.")

        # Revalidate role permissions at approval time
        if ctx.role == OrgRole.VIEWER:
            raise AuthorizationError("VIEWER role cannot approve workflow execution.")
        self._authorize_execution(ctx, detail)

        now = utc_now()
        run.approved_by = ctx.user_id
        run.approved_at = now
        run.approval_status = "approved"
        run.approval_note = note
        if run.status == "awaiting_approval":
            run.status = "planned"

        await self._audit(
            ctx,
            action="workflow.approved",
            workflow_id=run.id,
            correlation_id=correlation_id,
            metadata={
                "role": ctx.role.value,
                "plan_digest": run.plan_digest,
                "requires_approval": detail.requires_approval,
            },
        )
        return WorkflowApprovalResponse(
            workflow_id=run.id,
            status=run.status,  # type: ignore[arg-type]
            approval_status="approved",
            approved_by=run.approved_by,
            approved_at=run.approved_at,
            plan_digest=run.plan_digest,
            message="Workflow plan approved for execution.",
        )

    async def reject_workflow(
        self,
        ctx: CurrentContext,
        workflow_id: UUID,
        *,
        reason: str | None = None,
        correlation_id: str | None = None,
    ) -> WorkflowApprovalResponse:
        run = await self._load_run(ctx, workflow_id)
        if run.status not in ("planned", "awaiting_approval"):
            raise ExecutionConflictError(f"Workflow in status '{run.status}' cannot be rejected.")
        if ctx.role == OrgRole.VIEWER and run.initiated_by != ctx.user_id:
            raise AuthorizationError("You do not have permission to reject this workflow.")

        now = utc_now()
        run.approval_status = "rejected"
        run.approval_note = reason
        run.status = "cancelled"
        await self._audit(
            ctx,
            action="workflow.rejected",
            workflow_id=run.id,
            correlation_id=correlation_id,
            metadata={"role": ctx.role.value, "reason": reason},
        )
        return WorkflowApprovalResponse(
            workflow_id=run.id,
            status="cancelled",
            approval_status="rejected",
            approved_by=ctx.user_id,
            approved_at=now,
            plan_digest=run.plan_digest,
            message="Workflow plan rejected and cancelled.",
        )

    async def _validate_demo_fault(
        self,
        ctx: CurrentContext,
        detail: WorkflowPlanDetail,
        demo_fault: DemoFaultConfigRequest | None,
    ) -> DemoFaultConfigRequest | None:
        if demo_fault is None:
            return None
        if not self.settings.ENABLE_DEMO_FAILURE_INJECTION:
            raise AuthorizationError("Demo failure injection is disabled.")
        if ctx.role != OrgRole.ADMIN:
            raise AuthorizationError("Only ADMIN role may trigger controlled demo failures.")
        org_slug = (
            await self.session.execute(
                select(Organization.slug).where(Organization.id == ctx.organization_id)
            )
        ).scalar_one_or_none()
        if org_slug != self.settings.DEMO_ORGANIZATION_SLUG:
            raise AuthorizationError(
                "Controlled demo failure injection is restricted to the designated demo organization."
            )
        if not any(s.step_key == demo_fault.step_key for s in detail.steps):
            raise PlanIntegrityError(
                f"Demo fault target step '{demo_fault.step_key}' does not exist in workflow plan."
            )
        return demo_fault

    async def execute_workflow(
        self,
        ctx: CurrentContext,
        workflow_id: UUID,
        *,
        idempotency_key: str | None = None,
        demo_fault_injection: DemoFaultConfigRequest | None = None,
        correlation_id: str | None = None,
        event_callback: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    ) -> WorkflowExecutionResponse:
        return await self._run_workflow_execution(
            ctx,
            workflow_id,
            allow_resume=False,
            idempotency_key=idempotency_key,
            demo_fault_injection=demo_fault_injection,
            correlation_id=correlation_id,
            event_callback=event_callback,
        )

    async def resume_workflow(
        self,
        ctx: CurrentContext,
        workflow_id: UUID,
        *,
        demo_fault_injection: DemoFaultConfigRequest | None = None,
        correlation_id: str | None = None,
        event_callback: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
    ) -> WorkflowExecutionResponse:
        """Safely resume an interrupted, failed, or partially completed workflow from checkpoints."""
        return await self._run_workflow_execution(
            ctx,
            workflow_id,
            allow_resume=True,
            idempotency_key=None,
            demo_fault_injection=demo_fault_injection,
            correlation_id=correlation_id,
            event_callback=event_callback,
        )

    async def _run_workflow_execution(
        self,
        ctx: CurrentContext,
        workflow_id: UUID,
        *,
        allow_resume: bool,
        idempotency_key: str | None,
        demo_fault_injection: DemoFaultConfigRequest | None,
        correlation_id: str | None,
        event_callback: Callable[[dict[str, Any]], Awaitable[None]] | None,
    ) -> WorkflowExecutionResponse:
        seq = 0

        async def _emit(event_type: str, **payload: Any) -> None:
            nonlocal seq
            if event_callback is None:
                return
            seq += 1
            await event_callback(
                {
                    "sequence": seq,
                    "event_type": event_type,
                    "workflow_id": str(workflow_id),
                    "timestamp": utc_now().isoformat(),
                    **payload,
                }
            )

        run = await self._load_run(ctx, workflow_id)

        await self._audit(
            ctx,
            action="workflow.resume_requested" if allow_resume else "workflow.execution_requested",
            workflow_id=run.id,
            correlation_id=correlation_id,
            metadata={"role": ctx.role.value, "idempotency_key": idempotency_key},
        )

        # Idempotent replay check for completed run with same idempotency_key
        if (
            not allow_resume
            and idempotency_key
            and run.idempotency_key == idempotency_key
            and run.status in ("completed", "partially_completed")
        ):
            return self._build_execution_response(run)

        if run.status in TERMINAL_WORKFLOW_STATUSES:
            raise ExecutionConflictError(
                f"Workflow in terminal status '{run.status}' cannot be executed or resumed."
            )

        if run.expires_at is not None and _as_utc(run.expires_at) < utc_now():
            run.status = "expired"
            await self.session.flush()
            raise WorkflowExpiredError()

        if allow_resume:
            lease_expired = is_lease_expired(run)
            effective = (
                "interrupted"
                if (run.status in ("running", "recovering") and lease_expired)
                else run.status
            )
            eligible, reason = evaluate_recovery_eligibility(effective, run.error_code)
            if not eligible:
                raise ExecutionConflictError(
                    reason or f"Workflow in status '{run.status}' is not eligible for resumption."
                )
            if run.status in ("running", "recovering") and lease_expired:
                await self._audit(
                    ctx,
                    action="workflow.interrupted_detected",
                    workflow_id=run.id,
                    correlation_id=correlation_id,
                    metadata={
                        "previous_owner": run.execution_owner,
                        "previous_generation": run.execution_generation,
                    },
                )
        else:
            if run.status not in ("planned", "awaiting_approval"):
                raise ExecutionConflictError(
                    f"Workflow in status '{run.status}' cannot be executed."
                )

        detail = self._validate_plan_integrity(ctx, run)
        validated_fault = await self._validate_demo_fault(ctx, detail, demo_fault_injection)

        try:
            self._authorize_execution(ctx, detail)
        except AuthorizationError as exc:
            await self._audit(
                ctx,
                action="workflow.execution_denied",
                workflow_id=run.id,
                correlation_id=correlation_id,
                metadata={"role": ctx.role.value, "reason": str(exc)},
            )
            await self.session.commit()
            raise

        if detail.requires_approval and run.approval_status != "approved":
            if run.status == "planned":
                validate_workflow_transition(run.status, "awaiting_approval")
                run.status = "awaiting_approval"
                run.approval_status = "pending"
                await self._audit(
                    ctx,
                    action="workflow.approval_requested",
                    workflow_id=run.id,
                    correlation_id=correlation_id,
                    metadata={"role": ctx.role.value, "plan_digest": run.plan_digest},
                )
                await self.session.commit()
            raise ApprovalRequiredError()

        # Inspect durable checkpoints when resuming (invalidating dependents of non-reused steps)
        reused_checkpoints: dict[str, _StepOutcome] = {}
        if allow_resume:
            now_cp = utc_now()
            step_by_key = {s.step_key: s for s in run.steps}
            for sp in sorted(detail.steps, key=lambda s: s.step_index):
                action_def = self.registry.require(sp.action_id)
                if action_def.is_read_only and any(
                    dep not in reused_checkpoints for dep in sp.depends_on
                ):
                    continue
                reusable, artifact, _reason = is_checkpoint_reusable(
                    step_by_key.get(sp.step_key),
                    sp,
                    action=action_def,
                    workflow_id=run.id,
                    organization_id=ctx.organization_id,
                    now=now_cp,
                    default_freshness_seconds=self.settings.CHECKPOINT_FRESHNESS_SECONDS,
                )
                if reusable and artifact is not None:
                    orm_s = step_by_key[sp.step_key]
                    reused_checkpoints[sp.step_key] = _StepOutcome(
                        step_key=sp.step_key,
                        status="succeeded",
                        started_at=orm_s.started_at or now_cp,
                        completed_at=orm_s.completed_at or now_cp,
                        duration_ms=int(orm_s.duration_ms or 1),
                        verification_status="passed",
                        verification_notes=list(orm_s.verification_notes_json or [])
                        + ["Reused verified durable checkpoint."],
                        artifact=artifact,
                        output_keys=action_def.produced_artifacts,
                        attempt_count=int(orm_s.attempt_count or 1),
                        checkpoint_reused=True,
                        recovery_metadata=orm_s.recovery_metadata_json,
                    )

        # Atomic conditional claim with generation fencing
        attempt_id = uuid4()
        claim = await claim_workflow_execution(
            self.session,
            workflow_id=run.id,
            organization_id=ctx.organization_id,
            owner_id=self.owner_id,
            attempt_id=attempt_id,
            idempotency_key=idempotency_key,
            lease_seconds=self.settings.EXECUTION_LEASE_SECONDS,
            allow_resume=allow_resume,
        )
        if claim is None:
            await self.session.rollback()
            raise ExecutionConflictError()

        await self._audit(
            ctx,
            action="workflow.resumed" if allow_resume else "workflow.execution_started",
            workflow_id=run.id,
            correlation_id=correlation_id,
            metadata={
                "attempt_id": str(attempt_id),
                "owner": claim.owner_id,
                "generation": claim.generation,
                "reused_checkpoints": list(reused_checkpoints.keys()),
                "role": ctx.role.value,
            },
        )
        if validated_fault is not None:
            await self._audit(
                ctx,
                action="workflow.demo_fault_injected",
                workflow_id=run.id,
                correlation_id=correlation_id,
                metadata={
                    "step_key": validated_fault.step_key,
                    "scenario": validated_fault.scenario,
                    "fail_attempts": validated_fault.fail_attempts,
                    "simulated": True,
                },
            )
        if reused_checkpoints:
            await self._audit(
                ctx,
                action="workflow.checkpoint_reused",
                workflow_id=run.id,
                correlation_id=correlation_id,
                metadata={"step_keys": list(reused_checkpoints.keys())},
            )

        await self.session.commit()
        await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)
        await _emit(
            "workflow.resumed" if allow_resume else "workflow.started",
            status="recovering" if allow_resume else "running",
            total_steps=len(detail.steps),
            completed_steps=len(reused_checkpoints),
            reused_checkpoints=list(reused_checkpoints.keys()),
        )
        for cp_key, cp_outcome in reused_checkpoints.items():
            await _emit(
                "checkpoint.reused",
                step_key=cp_key,
                action_id=next((s.action_id for s in detail.steps if s.step_key == cp_key), ""),
                status="succeeded",
                duration_ms=cp_outcome.duration_ms,
            )

        t0 = self.clock_fn()
        deadline_monotonic = t0 + self.settings.WORKFLOW_EXECUTION_TIMEOUT_SECONDS
        step_outcomes: dict[str, _StepOutcome] = dict(reused_checkpoints)
        interrupted_step: str | None = None
        try:
            _, interrupted_step = await asyncio.wait_for(
                self._run_dag(
                    ctx,
                    detail,
                    claim=claim,
                    deadline_monotonic=deadline_monotonic,
                    reused_checkpoints=reused_checkpoints,
                    outcomes=step_outcomes,
                    demo_fault=validated_fault,
                    correlation_id=correlation_id,
                    emit=_emit,
                ),
                timeout=self.settings.WORKFLOW_EXECUTION_TIMEOUT_SECONDS,
            )
            overall_timed_out = False
        except TimeoutError:
            overall_timed_out = True

        total_duration_ms = max(1, int((self.clock_fn() - t0) * 1000))
        completed_at = utc_now()

        # Atomic fencing check + row lock on PostgreSQL before persisting final states
        bind = self.session.get_bind()
        is_pg = bind is not None and bind.dialect.name == "postgresql"
        if is_pg:
            await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)
            locked_stmt = (
                select(WorkflowRun)
                .options(selectinload(WorkflowRun.steps))
                .where(
                    WorkflowRun.organization_id == ctx.organization_id,
                    WorkflowRun.id == workflow_id,
                )
                .with_for_update()
            )
            run = (await self.session.execute(locked_stmt)).scalar_one_or_none()
            if (
                run is None
                or int(run.execution_generation or 0) != claim.generation
                or run.execution_owner != claim.owner_id
            ):
                raise ExecutionConflictError(
                    "Stale execution ownership detected; results were not committed."
                )
        else:
            if not await verify_claim_ownership(self.session, claim):
                raise ExecutionConflictError(
                    "Stale execution ownership detected; results were not committed."
                )
            run = await self._load_run(ctx, workflow_id)
        step_by_key: dict[str, WorkflowStep] = {s.step_key: s for s in run.steps}

        if interrupted_step is not None:
            interrupted_at = utc_now()
            completed_checkpoints: list[str] = []
            for step_plan in detail.steps:
                orm_step = step_by_key.get(step_plan.step_key)
                outcome = step_outcomes.get(step_plan.step_key)
                if orm_step is not None and outcome is not None and outcome.status == "succeeded":
                    orm_step.status = outcome.status
                    orm_step.started_at = outcome.started_at
                    orm_step.completed_at = outcome.completed_at
                    orm_step.duration_ms = outcome.duration_ms
                    orm_step.verification_status = outcome.verification_status
                    orm_step.verification_notes_json = outcome.verification_notes
                    orm_step.attempt_count = outcome.attempt_count
                    orm_step.params_digest = compute_params_digest(step_plan.parameters)
                    orm_step.recovery_metadata_json = outcome.recovery_metadata
                    if outcome.artifact is not None:
                        orm_step.output_json = outcome.artifact.model_dump(mode="json")
                    completed_checkpoints.append(step_plan.step_key)
            run.status = "interrupted"
            run.lease_expires_at = interrupted_at - timedelta(seconds=1)
            run.error_code = "SIMULATED_INTERRUPTION"
            run.error_message = (
                f"Controlled demo failure — synthetic interruption before '{interrupted_step}'."
            )
            run.recovery_metadata_json = {
                "simulated": True,
                "interrupted_at": interrupted_at.isoformat(),
                "target_step": interrupted_step,
                "completed_checkpoints": completed_checkpoints,
                "resumable": True,
            }
            await self._audit(
                ctx,
                action="workflow.interrupted",
                workflow_id=run.id,
                correlation_id=correlation_id,
                metadata={
                    "simulated": True,
                    "target_step": interrupted_step,
                    "completed_checkpoints": completed_checkpoints,
                },
            )
            await self.session.commit()
            resp = self._build_execution_response(run)
            await _emit(
                "workflow.interrupted",
                status="interrupted",
                can_resume=True,
                error_code="SIMULATED_INTERRUPTION",
                error_message=run.error_message,
                execution=resp.model_dump(mode="json"),
            )
            return resp

        succeeded_count = 0
        failed_count = 0
        skipped_count = 0
        total_retry_attempts = 0
        total_fallbacks = 0
        recovered_failures = 0
        reused_count = 0
        total_verification_ms = 0
        step_durations_ms: list[int] = []
        actual_db_ops = 0
        estimated_db_trips = 0
        artifacts_by_key: dict[str, dict[str, Any]] = {}
        workspace_contract: dict[str, Any] | None = None

        for step_plan in detail.steps:
            action_def = self.registry.require(step_plan.action_id)
            estimated_db_trips += action_def.estimated_db_round_trips
            orm_step = step_by_key.get(step_plan.step_key)
            outcome = step_outcomes.get(step_plan.step_key)
            if outcome is not None:
                total_retry_attempts += outcome.retry_attempts
                total_verification_ms += outcome.verification_ms
                actual_db_ops += outcome.db_operations_estimate
                step_durations_ms.append(outcome.duration_ms)
                if outcome.fallback_used:
                    total_fallbacks += 1
                if outcome.checkpoint_reused:
                    reused_count += 1
                if outcome.status == "succeeded" and (
                    outcome.retry_attempts > 0 or outcome.fallback_used or outcome.checkpoint_reused
                ):
                    recovered_failures += 1

                if orm_step is not None:
                    orm_step.status = outcome.status
                    orm_step.started_at = outcome.started_at
                    orm_step.completed_at = outcome.completed_at
                    orm_step.duration_ms = outcome.duration_ms
                    orm_step.verification_status = outcome.verification_status
                    orm_step.verification_notes_json = outcome.verification_notes
                    orm_step.error_code = outcome.error_code
                    orm_step.error_message = outcome.error_message
                    orm_step.attempt_count = outcome.attempt_count
                    orm_step.params_digest = compute_params_digest(step_plan.parameters)
                    orm_step.recovery_metadata_json = outcome.recovery_metadata
                    if outcome.artifact is not None:
                        dumped = outcome.artifact.model_dump(mode="json")
                        orm_step.output_json = dumped
                        artifacts_by_key[step_plan.step_key] = dumped
                        if step_plan.action_id == "compose_workspace":
                            workspace_contract = dumped
                if outcome.status == "succeeded":
                    succeeded_count += 1
                else:
                    failed_count += 1
            else:
                skipped_count += 1
                if orm_step is not None:
                    orm_step.status = "skipped"
                    orm_step.verification_status = "skipped"
                    orm_step.error_code = (
                        "WORKFLOW_TIMEOUT" if overall_timed_out else "DEPENDENCY_FAILED"
                    )
                    orm_step.error_message = (
                        "Workflow execution timeout reached."
                        if overall_timed_out
                        else "Skipped because an upstream dependency failed."
                    )

        final_status: WorkflowStatus
        verification_status: VerificationStatus
        error_code: str | None = None
        error_message: str | None = None

        if overall_timed_out:
            final_status = "failed"
            verification_status = "failed"
            error_code = "WORKFLOW_TIMEOUT"
            error_message = (
                f"Workflow exceeded overall execution timeout of "
                f"{self.settings.WORKFLOW_EXECUTION_TIMEOUT_SECONDS:.0f}s."
            )
        elif failed_count == 0 and skipped_count == 0 and succeeded_count == len(detail.steps):
            final_status = "completed"
            verification_status = "passed"
        elif succeeded_count > 0:
            non_compose_succeeded = sum(
                1
                for sp in detail.steps
                if sp.action_id != "compose_workspace"
                and step_outcomes.get(sp.step_key) is not None
                and step_outcomes[sp.step_key].status == "succeeded"
            )
            if non_compose_succeeded > 0:
                final_status = "partially_completed"
                verification_status = "partial"
            else:
                final_status = "failed"
                verification_status = "failed"
            first_err = next(
                (o for o in step_outcomes.values() if o.status == "failed"),
                None,
            )
            if first_err:
                error_code = first_err.error_code
                error_message = first_err.error_message
        else:
            final_status = "failed"
            verification_status = "failed"
            first_err = next(
                (o for o in step_outcomes.values() if o.status == "failed"),
                None,
            )
            if first_err:
                error_code = first_err.error_code
                error_message = first_err.error_message

        recovered = final_status == "completed" and (
            recovered_failures > 0
            or total_retry_attempts > 0
            or total_fallbacks > 0
            or reused_count > 0
        )
        run.status = final_status
        run.completed_at = completed_at
        run.execution_duration_ms = total_duration_ms
        run.verification_status = verification_status
        run.error_code = error_code
        run.error_message = error_message
        run.lease_expires_at = None
        run.result_summary = (
            f"{succeeded_count}/{len(detail.steps)} action(s) succeeded in {total_duration_ms}ms "
            f"(verification: {verification_status})."
        )
        run.recovery_metadata_json = {
            "recovered": recovered,
            "recovered_failures": recovered_failures,
            "retry_attempts": total_retry_attempts,
            "fallback_count": total_fallbacks,
            "checkpoint_reuse_count": reused_count,
            "simulated_fault": validated_fault.model_dump() if validated_fault else None,
            "resumed_from_checkpoint": allow_resume,
        }
        run.observability_json = build_observability_summary(
            planning_latency_ms=run.planning_latency_ms,
            wall_clock_execution_ms=total_duration_ms,
            step_durations_ms=step_durations_ms,
            verification_latency_ms=total_verification_ms,
            recovery_latency_ms=sum(
                o.duration_ms
                for o in step_outcomes.values()
                if o.retry_attempts > 0 or o.fallback_used
            ),
            retry_attempts=total_retry_attempts,
            fallback_attempts=total_fallbacks,
            checkpoint_reuse_count=reused_count,
            actual_db_operations=actual_db_ops,
            estimated_db_round_trips=estimated_db_trips,
            token_usage=run.token_usage_json,
            outcome=final_status,
        )
        run.results_json = {
            "workspace_contract": workspace_contract,
            "succeeded_steps": succeeded_count,
            "failed_steps": failed_count,
            "skipped_steps": skipped_count,
        }

        audit_action = (
            "workflow.execution_completed"
            if final_status == "completed"
            else "workflow.execution_partially_completed"
            if final_status == "partially_completed"
            else "workflow.execution_failed"
        )
        await self._audit(
            ctx,
            action=audit_action,
            workflow_id=run.id,
            correlation_id=correlation_id,
            metadata={
                "attempt_id": str(attempt_id),
                "generation": claim.generation,
                "duration_ms": total_duration_ms,
                "succeeded": succeeded_count,
                "failed": failed_count,
                "skipped": skipped_count,
                "retry_attempts": total_retry_attempts,
                "fallback_count": total_fallbacks,
                "checkpoint_reuse_count": reused_count,
                "verification_status": verification_status,
            },
        )
        await self.session.flush()
        response = self._build_execution_response(run)
        await _emit(
            "verification.completed",
            verification_status=verification_status,
            status=final_status,
        )
        await _emit(
            audit_action,
            status=final_status,
            verification_status=verification_status,
            duration_ms=total_duration_ms,
            completed_steps=succeeded_count,
            total_steps=len(detail.steps),
            execution=response.model_dump(mode="json"),
        )
        return response

    async def _run_dag(
        self,
        ctx: CurrentContext,
        detail: WorkflowPlanDetail,
        *,
        claim: ExecutionClaim,
        deadline_monotonic: float,
        reused_checkpoints: dict[str, _StepOutcome] | None = None,
        outcomes: dict[str, _StepOutcome] | None = None,
        demo_fault: DemoFaultConfigRequest | None = None,
        correlation_id: str | None = None,
        emit: Callable[..., Awaitable[None]] | None = None,
    ) -> tuple[dict[str, _StepOutcome], str | None]:
        """O(V log V + E) deterministic DAG scheduler with checkpoints, retries, and fallbacks."""
        step_map: dict[str, WorkflowStepPlan] = {s.step_key: s for s in detail.steps}
        dependents: dict[str, list[str]] = defaultdict(list)
        in_degree: dict[str, int] = {}

        for s in detail.steps:
            in_degree[s.step_key] = len(s.depends_on)
            for dep in s.depends_on:
                dependents[dep].append(s.step_key)

        produced_artifacts: dict[str, BaseModel] = {}
        if outcomes is None:
            outcomes = {}
        reused = reused_checkpoints or {}
        for cp_key, cp_outcome in reused.items():
            outcomes[cp_key] = cp_outcome
            if cp_outcome.artifact is not None:
                for art_name in cp_outcome.output_keys:
                    produced_artifacts[art_name] = cp_outcome.artifact
            for child in dependents.get(cp_key, []):
                in_degree[child] -= 1

        ready_heap: list[tuple[int, str]] = [
            (s.step_index, s.step_key)
            for s in detail.steps
            if s.step_key not in reused and in_degree[s.step_key] == 0
        ]
        heapq.heapify(ready_heap)

        bind = self.session.get_bind()
        is_sqlite = bind is not None and bind.dialect.name == "sqlite"
        max_concurrency = 1 if is_sqlite else self.settings.EXECUTION_MAX_CONCURRENCY
        semaphore = asyncio.Semaphore(max_concurrency)
        request_session_lock = asyncio.Lock()

        blocked_keys: set[str] = set()
        in_flight: dict[asyncio.Task[_StepOutcome], str] = {}

        def _mark_blocked_descendants(failed_key: str) -> None:
            queue = list(dependents.get(failed_key, []))
            while queue:
                child = queue.pop(0)
                if child not in blocked_keys:
                    blocked_keys.add(child)
                    queue.extend(dependents.get(child, []))

        async def _execute_one(step_plan: WorkflowStepPlan) -> _StepOutcome:
            async with semaphore:
                if emit is not None:
                    await emit(
                        "step.started",
                        step_key=step_plan.step_key,
                        action_id=step_plan.action_id,
                        status="running",
                    )
                return await self._execute_single_step(
                    ctx,
                    detail,
                    step_plan,
                    dict(produced_artifacts),
                    use_request_session=is_sqlite,
                    session_lock=request_session_lock if is_sqlite else None,
                    deadline_monotonic=deadline_monotonic,
                    demo_fault=demo_fault,
                    correlation_id=correlation_id,
                    emit=emit,
                )

        interrupted_step: str | None = None
        try:
            while ready_heap or in_flight:
                while ready_heap and interrupted_step is None:
                    _, key = heapq.heappop(ready_heap)
                    if key in blocked_keys:
                        continue
                    if (
                        demo_fault is not None
                        and demo_fault.scenario == "simulated_interruption"
                        and key == demo_fault.step_key
                    ):
                        interrupted_step = key
                        break
                    task = asyncio.create_task(_execute_one(step_map[key]))
                    in_flight[task] = key

                if not in_flight:
                    break

                done, _ = await asyncio.wait(in_flight.keys(), return_when=asyncio.FIRST_COMPLETED)
                for task in done:
                    key = in_flight.pop(task)
                    outcome = task.result()
                    outcomes[key] = outcome
                    if emit is not None:
                        await emit(
                            "step.completed" if outcome.status == "succeeded" else "step.failed",
                            step_key=key,
                            action_id=step_map[key].action_id,
                            status=outcome.status,
                            duration_ms=outcome.duration_ms,
                            attempt_count=outcome.attempt_count,
                            fallback_used=outcome.fallback_used,
                            fallback_action_id=outcome.fallback_action_id,
                            verification_status=outcome.verification_status,
                            error_code=outcome.error_code,
                            error_message=outcome.error_message,
                        )
                    if outcome.status == "succeeded" and outcome.artifact is not None:
                        for art_name in outcome.output_keys:
                            produced_artifacts[art_name] = outcome.artifact
                        if interrupted_step is None:
                            for child in dependents.get(key, []):
                                in_degree[child] -= 1
                                if in_degree[child] == 0 and child not in blocked_keys:
                                    heapq.heappush(ready_heap, (step_map[child].step_index, child))
                    else:
                        _mark_blocked_descendants(key)
                        if emit is not None:
                            for b_key in blocked_keys:
                                if b_key not in outcomes:
                                    await emit(
                                        "step.skipped",
                                        step_key=b_key,
                                        action_id=step_map[b_key].action_id,
                                        status="skipped",
                                    )

                if not is_sqlite:
                    async with self.session_factory() as lease_session:
                        await set_rls_tenant_context(
                            lease_session, ctx.user_id, ctx.organization_id
                        )
                        renewed = await renew_execution_lease(
                            lease_session,
                            claim,
                            lease_seconds=self.settings.EXECUTION_LEASE_SECONDS,
                        )
                        if not renewed:
                            await lease_session.rollback()
                            raise ExecutionConflictError(
                                "Stale execution ownership detected during lease renewal."
                            )
                        await lease_session.commit()
                if interrupted_step is not None and not in_flight:
                    break
        finally:
            if in_flight:
                remaining = list(in_flight.keys())
                for pending_task in remaining:
                    if not pending_task.done():
                        pending_task.cancel()
                with contextlib.suppress(TimeoutError, Exception):
                    await asyncio.wait_for(
                        asyncio.gather(*remaining, return_exceptions=True),
                        timeout=2.0,
                    )

        return outcomes, interrupted_step

    async def _is_cancellation_requested(
        self,
        ctx: CurrentContext,
        workflow_id: UUID,
        *,
        use_request_session: bool = True,
        session_lock: asyncio.Lock | None = None,
    ) -> bool:
        stmt = select(WorkflowRun.status).where(
            WorkflowRun.id == workflow_id,
            WorkflowRun.organization_id == ctx.organization_id,
        )
        if not use_request_session:
            async with self.session_factory() as iso_session:
                await set_rls_tenant_context(iso_session, ctx.user_id, ctx.organization_id)
                status_val = (await iso_session.execute(stmt)).scalar_one_or_none()
                return status_val == "cancelled"
        if session_lock is not None:
            async with session_lock:
                status_val = (await self.session.execute(stmt)).scalar_one_or_none()
                return status_val == "cancelled"
        status_val = (await self.session.execute(stmt)).scalar_one_or_none()
        return status_val == "cancelled"

    async def _run_action_attempt(
        self,
        ctx: CurrentContext,
        detail: WorkflowPlanDetail,
        step_plan: WorkflowStepPlan,
        action_id: str,
        timeout_seconds: float,
        upstream_artifacts: dict[str, BaseModel],
        *,
        use_request_session: bool,
        attempt: int,
        demo_fault: DemoFaultConfigRequest | None,
    ) -> tuple[BaseModel, list[str], int, int]:
        handler = self.handlers[action_id]

        async def _run_in_session(step_session: AsyncSession) -> tuple[BaseModel, list[str], int]:
            if not use_request_session:
                await set_rls_tenant_context(step_session, ctx.user_id, ctx.organization_id)
            else:
                await set_rls_tenant_context(step_session, ctx.user_id, ctx.organization_id)

            if (
                demo_fault is not None
                and demo_fault.step_key == step_plan.step_key
                and action_id == step_plan.action_id
                and attempt <= demo_fault.fail_attempts
            ):
                if demo_fault.scenario == "transient_timeout":
                    raise ActionExecutionError(
                        "SIMULATED_TRANSIENT_TIMEOUT",
                        f"Controlled demo failure — synthetic transient timeout on '{action_id}' (attempt {attempt}).",
                    )
                if demo_fault.scenario == "permanent_failure":
                    raise ActionExecutionError(
                        "SIMULATED_PERMANENT_FAILURE",
                        f"Controlled demo failure — synthetic permanent error on '{action_id}'.",
                    )
                if demo_fault.scenario == "fallback_trigger":
                    raise ActionExecutionError(
                        "SIMULATED_FALLBACK_TRIGGER",
                        f"Controlled demo failure — primary event evidence unavailable for '{action_id}'.",
                    )

            actx = ActionExecutionContext(
                user_ctx=ctx,
                workflow_id=detail.workflow_id,
                step_key=step_plan.step_key,
                session=step_session,
                parameters=step_plan.parameters,
                upstream_artifacts=upstream_artifacts,
                objective=detail.objective,
                intent_type=detail.normalized_intent.intent_type.value,
                time_label=detail.normalized_intent.time_label,
            )
            artifact = await asyncio.wait_for(handler(actx), timeout=timeout_seconds)
            vt0 = self.clock_fn()
            verification = await verify_action_output(action_id, artifact, actx)
            verification_ms = max(1, int((self.clock_fn() - vt0) * 1000))
            if not verification.passed:
                raise VerificationFailedError(
                    action_id,
                    verification.failure_reason or "Invariant verification failed.",
                )
            if not use_request_session:
                await step_session.commit()
            else:
                await step_session.flush()
            return artifact, verification.notes, verification_ms

        if use_request_session:
            try:
                artifact, notes, v_ms = await _run_in_session(self.session)
                return (
                    artifact,
                    notes,
                    v_ms,
                    self.registry.require(action_id).estimated_db_round_trips,
                )
            except Exception:
                await self.session.rollback()
                await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)
                raise

        async with self.session_factory() as step_session:
            try:
                artifact, notes, v_ms = await _run_in_session(step_session)
                return (
                    artifact,
                    notes,
                    v_ms,
                    self.registry.require(action_id).estimated_db_round_trips,
                )
            except Exception:
                await step_session.rollback()
                raise

    async def _execute_single_step(
        self,
        ctx: CurrentContext,
        detail: WorkflowPlanDetail,
        step_plan: WorkflowStepPlan,
        upstream_artifacts: dict[str, BaseModel],
        *,
        use_request_session: bool,
        session_lock: asyncio.Lock | None = None,
        deadline_monotonic: float,
        demo_fault: DemoFaultConfigRequest | None = None,
        correlation_id: str | None = None,
        emit: Callable[..., Awaitable[None]] | None = None,
    ) -> _StepOutcome:
        workflow_id = detail.workflow_id
        action = self.registry.require(step_plan.action_id)
        policy = RetryPolicy.from_settings(self.settings)
        effective_max = min(policy.max_attempts, action.max_attempts)
        started_at = utc_now()
        t0 = self.clock_fn()

        attempt_history: list[dict[str, Any]] = []
        last_classified: ClassifiedFailure | None = None
        total_db_ops = 0
        retry_attempts = 0
        attempt = 0

        while attempt < effective_max:
            attempt += 1
            try:
                artifact, notes, v_ms, db_ops = await self._run_action_attempt(
                    ctx,
                    detail,
                    step_plan,
                    step_plan.action_id,
                    action.timeout_seconds,
                    upstream_artifacts,
                    use_request_session=use_request_session,
                    attempt=attempt,
                    demo_fault=demo_fault,
                )
                total_db_ops += db_ops
                duration_ms = max(1, int((self.clock_fn() - t0) * 1000))
                rec_meta = (
                    {
                        "recovered": retry_attempts > 0,
                        "retry_attempts": retry_attempts,
                        "attempt_history": attempt_history,
                        "simulated": demo_fault is not None
                        and demo_fault.step_key == step_plan.step_key,
                    }
                    if attempt_history
                    else None
                )
                return _StepOutcome(
                    step_key=step_plan.step_key,
                    status="succeeded",
                    started_at=started_at,
                    completed_at=utc_now(),
                    duration_ms=duration_ms,
                    verification_status="passed",
                    verification_notes=notes,
                    artifact=artifact,
                    output_keys=action.produced_artifacts,
                    attempt_count=attempt,
                    retry_attempts=retry_attempts,
                    recovery_metadata=rec_meta,
                    db_operations_estimate=total_db_ops,
                    verification_ms=v_ms,
                )
            except Exception as exc:
                if not isinstance(
                    exc, ActionExecutionError | TimeoutError | VerificationFailedError
                ):
                    logger.exception("action_execution_failed action_id=%s", step_plan.action_id)
                classified = classify_exception(
                    exc,
                    action_id=step_plan.action_id,
                    workflow_id=workflow_id,
                    step_key=step_plan.step_key,
                    attempt=attempt,
                    correlation_id=correlation_id,
                )
                last_classified = classified
                attempt_history.append(classified.to_metadata())

                cancelled = await self._is_cancellation_requested(
                    ctx,
                    workflow_id,
                    use_request_session=use_request_session,
                    session_lock=session_lock,
                )
                can_retry = should_retry(
                    classified,
                    action=action,
                    attempt=attempt,
                    policy=policy,
                    deadline_monotonic=deadline_monotonic,
                    now_monotonic=self.clock_fn(),
                    cancellation_requested=cancelled,
                )
                if can_retry:
                    retry_attempts += 1
                    backoff_s = compute_backoff_seconds(
                        attempt,
                        policy,
                        retry_after_seconds=classified.retry_after_seconds,
                        jitter_fn=self.jitter_fn,
                    )
                    if emit is not None:
                        await emit(
                            "retry.scheduled",
                            step_key=step_plan.step_key,
                            action_id=step_plan.action_id,
                            attempt=attempt + 1,
                            backoff_ms=int(backoff_s * 1000),
                            error_code=classified.error_code,
                            error_message=classified.message,
                        )
                    await self.sleep_fn(backoff_s)
                    if await self._is_cancellation_requested(
                        ctx,
                        workflow_id,
                        use_request_session=use_request_session,
                        session_lock=session_lock,
                    ):
                        break
                    if emit is not None:
                        await emit(
                            "retry.started",
                            step_key=step_plan.step_key,
                            action_id=step_plan.action_id,
                            attempt=attempt + 1,
                            status="retrying",
                        )
                    continue
                break

        # Attempt registered semantically compatible fallback if eligible
        if (
            last_classified is not None
            and last_classified.fallback_eligible
            and action.fallback_action_id is not None
        ):
            fb_action = self.registry.get(action.fallback_action_id)
            if (
                fb_action is not None
                and fb_action.execution_enabled
                and fb_action.action_id in self.handlers
                and ctx.role in fb_action.allowed_roles
            ):
                if emit is not None:
                    await emit(
                        "fallback.selected",
                        step_key=step_plan.step_key,
                        action_id=step_plan.action_id,
                        fallback_action_id=fb_action.action_id,
                        reason=last_classified.message,
                    )
                try:
                    artifact, notes, v_ms, db_ops = await self._run_action_attempt(
                        ctx,
                        detail,
                        step_plan,
                        fb_action.action_id,
                        fb_action.timeout_seconds,
                        upstream_artifacts,
                        use_request_session=use_request_session,
                        attempt=attempt + 1,
                        demo_fault=None,
                    )
                    total_db_ops += db_ops
                    if emit is not None:
                        await emit(
                            "fallback.succeeded",
                            step_key=step_plan.step_key,
                            action_id=step_plan.action_id,
                            fallback_action_id=fb_action.action_id,
                        )
                    return _StepOutcome(
                        step_key=step_plan.step_key,
                        status="succeeded",
                        started_at=started_at,
                        completed_at=utc_now(),
                        duration_ms=max(1, int((self.clock_fn() - t0) * 1000)),
                        verification_status="passed",
                        verification_notes=notes
                        + [f"Recovered via registered fallback '{fb_action.action_id}'."],
                        artifact=artifact,
                        output_keys=fb_action.produced_artifacts,
                        attempt_count=attempt + 1,
                        retry_attempts=retry_attempts,
                        fallback_used=True,
                        fallback_action_id=fb_action.action_id,
                        recovery_metadata={
                            "recovered": True,
                            "fallback_used": True,
                            "fallback_action_id": fb_action.action_id,
                            "retry_attempts": retry_attempts,
                            "attempt_history": attempt_history,
                            "simulated": demo_fault is not None
                            and demo_fault.step_key == step_plan.step_key,
                        },
                        db_operations_estimate=total_db_ops,
                        verification_ms=v_ms,
                    )
                except Exception as fb_exc:
                    fb_classified = classify_exception(
                        fb_exc,
                        action_id=fb_action.action_id,
                        workflow_id=workflow_id,
                        step_key=step_plan.step_key,
                        attempt=attempt + 1,
                        correlation_id=correlation_id,
                    )
                    attempt_history.append(fb_classified.to_metadata())
                    last_classified = fb_classified

        final_err = last_classified
        return _StepOutcome(
            step_key=step_plan.step_key,
            status="failed",
            started_at=started_at,
            completed_at=utc_now(),
            duration_ms=max(1, int((self.clock_fn() - t0) * 1000)),
            verification_status="failed",
            verification_notes=[final_err.message] if final_err else ["Action failed."],
            error_code=final_err.error_code if final_err else "INTERNAL_ERROR",
            error_message=final_err.message if final_err else "Action execution failed safely.",
            attempt_count=max(1, attempt),
            retry_attempts=retry_attempts,
            recovery_metadata={
                "recovered": False,
                "retry_attempts": retry_attempts,
                "attempt_history": attempt_history,
                "recovery_recommendation": final_err.recovery_recommendation if final_err else None,
                "simulated": demo_fault is not None and demo_fault.step_key == step_plan.step_key,
            },
            db_operations_estimate=total_db_ops,
        )

    def _build_execution_response(self, run: WorkflowRun) -> WorkflowExecutionResponse:
        detail = WorkflowPlanDetail.model_validate(run.plan_json)
        step_by_key = {s.step_key: s for s in run.steps}
        step_results: list[WorkflowStepExecutionResult] = []
        workspace_contract = (
            run.results_json.get("workspace_contract")
            if isinstance(run.results_json, dict)
            else None
        )

        for sp in detail.steps:
            orm_s = step_by_key.get(sp.step_key)
            step_results.append(
                WorkflowStepExecutionResult(
                    step_key=sp.step_key,
                    step_index=sp.step_index,
                    action_id=sp.action_id,
                    action_name=sp.action_name,
                    status=(orm_s.status if orm_s else "pending"),  # type: ignore[arg-type]
                    risk_level=sp.risk_level,
                    is_read_only=sp.is_read_only,
                    depends_on=sp.depends_on,
                    started_at=orm_s.started_at if orm_s else None,
                    completed_at=orm_s.completed_at if orm_s else None,
                    duration_ms=orm_s.duration_ms if orm_s else None,
                    verification_status=(orm_s.verification_status if orm_s else None),  # type: ignore[arg-type]
                    verification_notes=list(orm_s.verification_notes_json or []) if orm_s else [],
                    error_code=orm_s.error_code if orm_s else None,
                    error_message=orm_s.error_message if orm_s else None,
                    attempt_count=int(orm_s.attempt_count or 0) if orm_s else 0,
                    recovery_metadata=orm_s.recovery_metadata_json if orm_s else None,
                    output_artifact=orm_s.output_json if orm_s else None,
                )
            )

        approval_status: ApprovalStatus = (
            run.approval_status  # type: ignore[assignment]
            if run.approval_status in ("not_required", "pending", "approved", "rejected")
            else ("pending" if detail.requires_approval else "not_required")
        )

        lease_expired = is_lease_expired(run)
        effective_status: WorkflowStatus = (
            "interrupted"
            if (run.status in ("running", "recovering") and lease_expired)
            else run.status  # type: ignore[assignment]
        )
        can_resume, recovery_ineligibility_reason = evaluate_recovery_eligibility(
            effective_status, run.error_code
        )

        return WorkflowExecutionResponse(
            workflow_id=run.id,
            objective=run.intent_text,
            status=effective_status,
            plan_version=run.plan_version,
            plan_digest=run.plan_digest,
            risk_level=run.risk_level,  # type: ignore[arg-type]
            requires_approval=detail.requires_approval,
            approval_status=approval_status,
            approved_by=run.approved_by,
            approved_at=run.approved_at,
            execution_attempt_id=run.execution_attempt_id,
            execution_generation=int(run.execution_generation or 0),
            execution_owner=run.execution_owner,
            lease_expires_at=run.lease_expires_at,
            can_resume=can_resume,
            recovery_ineligibility_reason=recovery_ineligibility_reason,
            started_at=run.started_at,
            completed_at=run.completed_at,
            execution_duration_ms=run.execution_duration_ms,
            verification_status=run.verification_status,  # type: ignore[arg-type]
            result_summary=run.result_summary,
            error_code=run.error_code,
            error_message=run.error_message,
            recovery_summary=run.recovery_metadata_json,
            observability=run.observability_json,
            steps=step_results,
            workspace_contract=workspace_contract,
        )

    async def get_execution_status(
        self, ctx: CurrentContext, workflow_id: UUID
    ) -> WorkflowExecutionResponse:
        run = await self._load_run(ctx, workflow_id)
        return self._build_execution_response(run)

    async def get_adaptive_workspace(
        self, ctx: CurrentContext, workflow_id: UUID
    ) -> AdaptiveWorkspaceResponse:
        run = await self._load_run(ctx, workflow_id)
        detail = WorkflowPlanDetail.model_validate(run.plan_json)
        execution = self._build_execution_response(run)

        artifacts: dict[str, dict[str, Any]] = {}
        for step in execution.steps:
            if step.status == "succeeded" and isinstance(step.output_artifact, dict):
                art_type = str(step.output_artifact.get("artifact_type") or step.step_key)
                if art_type != "workspace_layout":
                    artifacts[art_type] = normalize_export_artifact(
                        step.output_artifact,
                        fallback_start=detail.normalized_intent.period_start,
                        fallback_end=detail.normalized_intent.period_end,
                    )

        raw_ws = execution.workspace_contract
        if isinstance(raw_ws, dict) and raw_ws.get("schema_version") == "2.0":
            workspace_dict = raw_ws
        else:
            composed = compose_workspace_contract(
                workflow_id=run.id,
                objective=detail.objective,
                intent_type=detail.normalized_intent.intent_type.value,
                time_label=detail.normalized_intent.time_label,
                role=ctx.role,
                requested_output=detail.normalized_intent.requested_output.value,
                upstream_artifacts=artifacts,
                verification_status=execution.verification_status or "passed",
            )
            workspace_dict = composed.model_dump(mode="json")

        return AdaptiveWorkspaceResponse(
            workflow_id=run.id,
            status=execution.status,
            objective=detail.objective,
            normalized_time_window=detail.normalized_intent.time_label,
            authoritative_role=ctx.role,
            risk_level=execution.risk_level,
            requires_approval=execution.requires_approval,
            approval_status=execution.approval_status,
            verification_status=execution.verification_status,
            planning_latency_ms=run.planning_latency_ms,
            execution_duration_ms=execution.execution_duration_ms,
            workspace=workspace_dict,
            artifacts=artifacts,
            plan=detail.model_copy(
                update={"status": execution.status, "approval_status": execution.approval_status}
            ),
            execution=execution,
        )
