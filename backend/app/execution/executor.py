import asyncio
import heapq
import time
from collections import defaultdict
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthorizationError, NotFoundError
from app.core.logging import get_logger
from app.core.security import CurrentContext, OrgRole
from app.db.base import utc_now
from app.db.session import get_session_factory, set_rls_tenant_context
from app.execution.context import ActionExecutionContext
from app.execution.errors import (
    ActionExecutionError,
    ActionTimeoutError,
    ApprovalRequiredError,
    ExecutionConflictError,
    PlanIntegrityError,
    VerificationFailedError,
    WorkflowExpiredError,
)
from app.execution.export_contract import normalize_export_artifact
from app.execution.handlers import ACTION_HANDLERS, ActionHandler
from app.execution.integrity import compute_plan_digest
from app.execution.verifier import verify_action_output
from app.execution.workspace_composer import compose_workspace_contract
from app.models.operations import AuditLog, WorkflowRun, WorkflowStep
from app.schemas.workflow import (
    AdaptiveWorkspaceResponse,
    ApprovalStatus,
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
from sqlalchemy import select, update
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
    ) -> None:
        self.session = session
        self.session_factory = session_factory or get_session_factory()
        self.registry = registry
        self.handlers = handlers if handlers is not None else ACTION_HANDLERS
        self.settings = settings or get_settings()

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

    async def execute_workflow(
        self,
        ctx: CurrentContext,
        workflow_id: UUID,
        *,
        idempotency_key: str | None = None,
        correlation_id: str | None = None,
        event_callback: Callable[[dict[str, Any]], Awaitable[None]] | None = None,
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
            action="workflow.execution_requested",
            workflow_id=run.id,
            correlation_id=correlation_id,
            metadata={"role": ctx.role.value, "idempotency_key": idempotency_key},
        )

        # Idempotent replay check for completed run with same idempotency_key
        if (
            idempotency_key
            and run.idempotency_key == idempotency_key
            and run.status
            in (
                "completed",
                "partially_completed",
            )
        ):
            return self._build_execution_response(run)

        if run.expires_at is not None and _as_utc(run.expires_at) < utc_now():
            run.status = "expired"
            await self.session.flush()
            raise WorkflowExpiredError()

        if run.status not in ("planned", "awaiting_approval"):
            raise ExecutionConflictError(f"Workflow in status '{run.status}' cannot be executed.")

        detail = self._validate_plan_integrity(ctx, run)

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

        # Atomic conditional claim: only ONE concurrent caller can transition into 'running'
        attempt_id = uuid4()
        started_at = utc_now()
        claim_stmt = (
            update(WorkflowRun)
            .where(
                WorkflowRun.id == run.id,
                WorkflowRun.organization_id == ctx.organization_id,
                WorkflowRun.status.in_(("planned", "awaiting_approval")),
            )
            .values(
                status="running",
                execution_attempt_id=attempt_id,
                idempotency_key=idempotency_key,
                started_at=started_at,
                updated_at=started_at,
            )
        )
        claim_res = await self.session.execute(claim_stmt)
        if getattr(claim_res, "rowcount", 0) != 1:
            await self.session.rollback()
            raise ExecutionConflictError()

        await self._audit(
            ctx,
            action="workflow.execution_started",
            workflow_id=run.id,
            correlation_id=correlation_id,
            metadata={"attempt_id": str(attempt_id), "role": ctx.role.value},
        )
        await self.session.commit()
        await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)
        await _emit(
            "workflow.started",
            status="running",
            total_steps=len(detail.steps),
            completed_steps=0,
        )

        t0 = time.perf_counter()
        try:
            step_outcomes = await asyncio.wait_for(
                self._run_dag(ctx, detail, emit=_emit),
                timeout=self.settings.WORKFLOW_EXECUTION_TIMEOUT_SECONDS,
            )
            overall_timed_out = False
        except TimeoutError:
            step_outcomes = {}
            overall_timed_out = True

        total_duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        completed_at = utc_now()

        # Persist final step states and workflow summary in the request session
        run = await self._load_run(ctx, workflow_id)
        step_by_key: dict[str, WorkflowStep] = {s.step_key: s for s in run.steps}

        succeeded_count = 0
        failed_count = 0
        skipped_count = 0
        artifacts_by_key: dict[str, dict[str, Any]] = {}
        workspace_contract: dict[str, Any] | None = None

        for step_plan in detail.steps:
            orm_step = step_by_key.get(step_plan.step_key)
            outcome = step_outcomes.get(step_plan.step_key)
            if outcome is not None:
                if orm_step is not None:
                    orm_step.status = outcome.status
                    orm_step.started_at = outcome.started_at
                    orm_step.completed_at = outcome.completed_at
                    orm_step.duration_ms = outcome.duration_ms
                    orm_step.verification_status = outcome.verification_status
                    orm_step.verification_notes_json = outcome.verification_notes
                    orm_step.error_code = outcome.error_code
                    orm_step.error_message = outcome.error_message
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
            # Meaningful non-compose results exist even if a branch failed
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

        run.status = final_status
        run.completed_at = completed_at
        run.execution_duration_ms = total_duration_ms
        run.verification_status = verification_status
        run.error_code = error_code
        run.error_message = error_message
        run.result_summary = (
            f"{succeeded_count}/{len(detail.steps)} action(s) succeeded in {total_duration_ms}ms "
            f"(verification: {verification_status})."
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
                "duration_ms": total_duration_ms,
                "succeeded": succeeded_count,
                "failed": failed_count,
                "skipped": skipped_count,
                "verification_status": verification_status,
            },
        )
        await self.session.flush()
        response = self._build_execution_response(run)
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
        emit: Callable[..., Awaitable[None]] | None = None,
    ) -> dict[str, _StepOutcome]:
        """O(V log V + E) deterministic DAG scheduler with bounded concurrency."""
        step_map: dict[str, WorkflowStepPlan] = {s.step_key: s for s in detail.steps}
        dependents: dict[str, list[str]] = defaultdict(list)
        in_degree: dict[str, int] = {}

        for s in detail.steps:
            in_degree[s.step_key] = len(s.depends_on)
            for dep in s.depends_on:
                dependents[dep].append(s.step_key)

        ready_heap: list[tuple[int, str]] = [
            (s.step_index, s.step_key) for s in detail.steps if in_degree[s.step_key] == 0
        ]
        heapq.heapify(ready_heap)

        bind = self.session.get_bind()
        is_sqlite = bind is not None and bind.dialect.name == "sqlite"
        max_concurrency = 1 if is_sqlite else self.settings.EXECUTION_MAX_CONCURRENCY
        semaphore = asyncio.Semaphore(max_concurrency)

        produced_artifacts: dict[str, BaseModel] = {}
        outcomes: dict[str, _StepOutcome] = {}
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
                )

        while ready_heap or in_flight:
            while ready_heap:
                _, key = heapq.heappop(ready_heap)
                if key in blocked_keys:
                    continue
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
                        verification_status=outcome.verification_status,
                        error_code=outcome.error_code,
                        error_message=outcome.error_message,
                    )
                if outcome.status == "succeeded" and outcome.artifact is not None:
                    for art_name in outcome.output_keys:
                        produced_artifacts[art_name] = outcome.artifact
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

        return outcomes

    async def _execute_single_step(
        self,
        ctx: CurrentContext,
        detail: WorkflowPlanDetail,
        step_plan: WorkflowStepPlan,
        upstream_artifacts: dict[str, BaseModel],
        *,
        use_request_session: bool,
    ) -> _StepOutcome:
        workflow_id = detail.workflow_id
        action = self.registry.require(step_plan.action_id)
        handler = self.handlers[step_plan.action_id]
        started_at = utc_now()
        t0 = time.perf_counter()

        async def _run_with_session(step_session: AsyncSession) -> _StepOutcome:
            if not use_request_session:
                await set_rls_tenant_context(step_session, ctx.user_id, ctx.organization_id)
            actx = ActionExecutionContext(
                user_ctx=ctx,
                workflow_id=workflow_id,
                step_key=step_plan.step_key,
                session=step_session,
                parameters=step_plan.parameters,
                upstream_artifacts=upstream_artifacts,
                objective=detail.objective,
                intent_type=detail.normalized_intent.intent_type.value,
                time_label=detail.normalized_intent.time_label,
            )
            artifact = await asyncio.wait_for(handler(actx), timeout=action.timeout_seconds)
            verification = await verify_action_output(step_plan.action_id, artifact, actx)
            if not verification.passed:
                raise VerificationFailedError(
                    step_plan.action_id,
                    verification.failure_reason or "Invariant verification failed.",
                )
            if not use_request_session:
                await step_session.commit()
            else:
                await step_session.flush()
            duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
            return _StepOutcome(
                step_key=step_plan.step_key,
                status="succeeded",
                started_at=started_at,
                completed_at=utc_now(),
                duration_ms=duration_ms,
                verification_status="passed",
                verification_notes=verification.notes,
                artifact=artifact,
                output_keys=action.produced_artifacts,
            )

        try:
            if use_request_session:
                return await _run_with_session(self.session)
            async with self.session_factory() as step_session:
                try:
                    return await _run_with_session(step_session)
                except Exception:
                    await step_session.rollback()
                    raise
        except TimeoutError:
            err = ActionTimeoutError(step_plan.action_id, action.timeout_seconds)
            return _StepOutcome(
                step_key=step_plan.step_key,
                status="failed",
                started_at=started_at,
                completed_at=utc_now(),
                duration_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                verification_status="failed",
                verification_notes=[err.message],
                error_code=err.code,
                error_message=err.message,
            )
        except ActionExecutionError as exc:
            return _StepOutcome(
                step_key=step_plan.step_key,
                status="failed",
                started_at=started_at,
                completed_at=utc_now(),
                duration_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                verification_status="failed",
                verification_notes=[exc.message],
                error_code=exc.code,
                error_message=exc.message,
            )
        except Exception as exc:
            logger.exception("action_execution_failed action_id=%s", step_plan.action_id)
            return _StepOutcome(
                step_key=step_plan.step_key,
                status="failed",
                started_at=started_at,
                completed_at=utc_now(),
                duration_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                verification_status="failed",
                verification_notes=["Unexpected internal execution error."],
                error_code="ACTION_EXECUTION_ERROR",
                error_message=f"Action '{step_plan.action_id}' failed safely ({type(exc).__name__}).",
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
                    output_artifact=orm_s.output_json if orm_s else None,
                )
            )

        approval_status: ApprovalStatus = (
            run.approval_status  # type: ignore[assignment]
            if run.approval_status in ("not_required", "pending", "approved", "rejected")
            else ("pending" if detail.requires_approval else "not_required")
        )

        return WorkflowExecutionResponse(
            workflow_id=run.id,
            objective=run.intent_text,
            status=run.status,  # type: ignore[arg-type]
            plan_version=run.plan_version,
            plan_digest=run.plan_digest,
            risk_level=run.risk_level,  # type: ignore[arg-type]
            requires_approval=detail.requires_approval,
            approval_status=approval_status,
            approved_by=run.approved_by,
            approved_at=run.approved_at,
            execution_attempt_id=run.execution_attempt_id,
            started_at=run.started_at,
            completed_at=run.completed_at,
            execution_duration_ms=run.execution_duration_ms,
            verification_status=run.verification_status,  # type: ignore[arg-type]
            result_summary=run.result_summary,
            error_code=run.error_code,
            error_message=run.error_message,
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
