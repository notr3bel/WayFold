from datetime import timedelta
from typing import Any
from uuid import UUID

from app.core.config import get_settings
from app.core.security import CurrentContext, OrgRole
from app.db.base import utc_now
from app.execution.integrity import compute_plan_digest
from app.models.operations import AuditLog, WorkflowRun, WorkflowStep
from app.models.organization import Profile
from app.schemas.workflow import WorkflowPlanDetail
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload


class WorkflowRepository:
    """Tenant-isolated persistence for workflow plans and planning audit records."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_workflow_plan(
        self,
        ctx: CurrentContext,
        plan: WorkflowPlanDetail,
        correlation_id: str | None = None,
    ) -> WorkflowRun:
        token_usage = None
        if plan.diagnostics.input_tokens is not None or plan.diagnostics.output_tokens is not None:
            token_usage = {
                "input_tokens": plan.diagnostics.input_tokens,
                "output_tokens": plan.diagnostics.output_tokens,
            }

        settings = get_settings()
        run = WorkflowRun(
            id=plan.workflow_id,
            organization_id=ctx.organization_id,
            initiated_by=ctx.user_id,
            intent_text=plan.objective,
            status=plan.status,
            plan_version=plan.plan_version,
            plan_digest=compute_plan_digest(plan),
            expires_at=utc_now() + timedelta(hours=settings.PLAN_TTL_HOURS),
            approval_status="pending" if plan.requires_approval else "not_required",
            risk_level=plan.risk_level,
            action_count=len(plan.steps),
            planning_latency_ms=plan.diagnostics.total_latency_ms,
            provider_model=plan.diagnostics.provider_model,
            token_usage_json=token_usage,
            plan_json=plan.model_dump(mode="json"),
        )
        self.session.add(run)
        await self.session.flush()

        for step in plan.steps:
            self.session.add(
                WorkflowStep(
                    organization_id=ctx.organization_id,
                    workflow_run_id=run.id,
                    step_index=step.step_index,
                    step_key=step.step_key,
                    action_name=step.action_id,
                    status="pending",
                    risk_level=step.risk_level,
                    depends_on_json=step.depends_on,
                    input_json=step.parameters,
                )
            )

        self.session.add(
            AuditLog(
                organization_id=ctx.organization_id,
                actor_user_id=ctx.user_id,
                action="workflow.plan_created",
                resource_type="workflow_run",
                resource_id=str(run.id),
                correlation_id=correlation_id,
                metadata_json={
                    "intent_type": plan.normalized_intent.intent_type.value,
                    "action_count": len(plan.steps),
                    "risk_level": plan.risk_level,
                    "role": ctx.role.value,
                },
            )
        )
        await self.session.flush()
        return run

    async def record_planning_audit(
        self,
        ctx: CurrentContext,
        *,
        action: str,
        resource_id: str | None = None,
        correlation_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        self.session.add(
            AuditLog(
                organization_id=ctx.organization_id,
                actor_user_id=ctx.user_id,
                action=action,
                resource_type="workflow_run",
                resource_id=resource_id,
                correlation_id=correlation_id,
                metadata_json=metadata,
            )
        )
        await self.session.flush()

    async def list_workflows(
        self,
        ctx: CurrentContext,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        status: str | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        filters = [WorkflowRun.organization_id == ctx.organization_id]
        if ctx.role == OrgRole.VIEWER:
            filters.append(WorkflowRun.initiated_by == ctx.user_id)
        if status:
            filters.append(WorkflowRun.status == status)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    WorkflowRun.intent_text.ilike(pattern),
                    WorkflowRun.provider_model.ilike(pattern),
                )
            )

        count_stmt = select(func.count(WorkflowRun.id)).where(*filters)
        total_items = int((await self.session.execute(count_stmt)).scalar_one() or 0)

        stmt = (
            select(
                WorkflowRun.id,
                WorkflowRun.intent_text,
                WorkflowRun.status,
                WorkflowRun.plan_version,
                WorkflowRun.risk_level,
                WorkflowRun.action_count,
                WorkflowRun.planning_latency_ms,
                WorkflowRun.provider_model,
                WorkflowRun.initiated_by,
                Profile.email.label("initiator_email"),
                WorkflowRun.created_at,
                WorkflowRun.updated_at,
            )
            .outerjoin(Profile, Profile.id == WorkflowRun.initiated_by)
            .where(*filters)
            .order_by(WorkflowRun.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = (await self.session.execute(stmt)).all()
        items = [
            {
                "id": r.id,
                "intent_text": r.intent_text,
                "status": r.status,
                "plan_version": r.plan_version,
                "risk_level": r.risk_level,
                "action_count": r.action_count,
                "planning_latency_ms": r.planning_latency_ms,
                "provider_model": r.provider_model,
                "initiated_by": r.initiated_by,
                "initiator_email": r.initiator_email,
                "created_at": r.created_at,
                "updated_at": r.updated_at,
            }
            for r in rows
        ]
        return items, total_items

    async def get_workflow(self, ctx: CurrentContext, workflow_id: UUID) -> WorkflowRun | None:
        stmt = (
            select(WorkflowRun)
            .options(selectinload(WorkflowRun.steps))
            .where(
                WorkflowRun.organization_id == ctx.organization_id,
                WorkflowRun.id == workflow_id,
            )
        )
        if ctx.role == OrgRole.VIEWER:
            stmt = stmt.where(WorkflowRun.initiated_by == ctx.user_id)
        return (await self.session.execute(stmt)).scalar_one_or_none()
