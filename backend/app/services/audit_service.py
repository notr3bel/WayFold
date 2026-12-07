from datetime import UTC, datetime
from statistics import median
from typing import Any
from uuid import UUID

from app.core.exceptions import AuthorizationError, NotFoundError
from app.core.security import CurrentContext, OrgRole
from app.db.session import set_rls_tenant_context
from app.models.operations import AuditLog, WorkflowRun
from app.models.organization import Profile
from app.schemas.audit import (
    AuditLogItem,
    AuditLogListResponse,
    AuditLogSummary,
    AuditOutcome,
)
from sqlalchemy import and_, func, not_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

SENSITIVE_METADATA_KEYS = frozenset(
    {
        "password",
        "token",
        "access_token",
        "refresh_token",
        "secret",
        "api_key",
        "database_url",
        "runtime_database_url",
        "authorization",
        "cookie",
    }
)

RECOVERY_ACTIONS = frozenset(
    {
        "workflow.resumed",
        "workflow.resume_requested",
        "workflow.checkpoint_reused",
        "workflow.retry_scheduled",
        "workflow.fallback_selected",
        "workflow.interrupted",
        "workflow.interrupted_detected",
        "workflow.demo_fault_injected",
    }
)


def derive_audit_outcome(action: str, metadata: dict[str, Any] | None = None) -> AuditOutcome:
    lowered = action.lower()
    if any(k in lowered for k in ("denied", "failed", "rejected", "error", "interrupted")):
        return "failure"
    if any(k in lowered for k in ("retry", "fallback", "demo_fault", "partially_completed")):
        return "warning"
    if any(k in lowered for k in ("completed", "approved", "reused", "exported", "verified")):
        return "success"
    if metadata and metadata.get("recovered") is True:
        return "success"
    return "info"


def sanitize_audit_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
    if not isinstance(metadata, dict):
        return {}
    cleaned: dict[str, Any] = {}
    for idx, (k, v) in enumerate(metadata.items()):
        if idx >= 24:
            break
        key_str = str(k)[:64]
        if any(s in key_str.lower() for s in SENSITIVE_METADATA_KEYS):
            cleaned[key_str] = "[REDACTED]"
            continue
        if isinstance(v, str):
            cleaned[key_str] = v[:300]
        elif isinstance(v, list):
            cleaned[key_str] = [str(item)[:120] for item in v[:12]]
        elif isinstance(v, (int, float, bool)) or v is None:
            cleaned[key_str] = v
        else:
            cleaned[key_str] = str(v)[:200]
    return cleaned


class AuditService:
    """Organization-scoped, role-enforced audit trail and observability query service."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_audit_logs(
        self,
        ctx: CurrentContext,
        *,
        page: int = 1,
        page_size: int = 20,
        action: str | None = None,
        outcome: AuditOutcome | None = None,
        workflow_id: UUID | None = None,
        actor_user_id: UUID | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> AuditLogListResponse:
        await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)

        filters = [AuditLog.organization_id == ctx.organization_id]
        if ctx.role != OrgRole.ADMIN:
            filters.append(AuditLog.actor_user_id == ctx.user_id)
        elif actor_user_id is not None:
            filters.append(AuditLog.actor_user_id == actor_user_id)

        if action:
            filters.append(AuditLog.action.ilike(f"%{action.strip()}%"))
        if workflow_id is not None:
            filters.append(AuditLog.resource_type == "workflow_run")
            filters.append(AuditLog.resource_id == str(workflow_id))
        if start_date is not None:
            dt = start_date if start_date.tzinfo else start_date.replace(tzinfo=UTC)
            filters.append(AuditLog.created_at >= dt)
        if end_date is not None:
            dt = end_date if end_date.tzinfo else end_date.replace(tzinfo=UTC)
            filters.append(AuditLog.created_at <= dt)

        if outcome is not None:
            failure_pred = or_(
                *(
                    AuditLog.action.ilike(f"%{k}%")
                    for k in ("denied", "failed", "rejected", "error", "interrupted")
                )
            )
            warning_pred = and_(
                not_(failure_pred),
                or_(
                    *(
                        AuditLog.action.ilike(f"%{k}%")
                        for k in ("retry", "fallback", "demo_fault", "partially_completed")
                    )
                ),
            )
            success_action_pred = or_(
                *(
                    AuditLog.action.ilike(f"%{k}%")
                    for k in ("completed", "approved", "reused", "exported", "verified")
                )
            )
            recovered_pred = AuditLog.metadata_json["recovered"].as_boolean().is_(True)
            if outcome == "failure":
                filters.append(failure_pred)
            elif outcome == "warning":
                filters.append(warning_pred)
            elif outcome == "success":
                filters.append(
                    and_(
                        not_(failure_pred),
                        not_(warning_pred),
                        or_(success_action_pred, recovered_pred),
                    )
                )
            else:
                filters.append(
                    and_(
                        not_(failure_pred),
                        not_(warning_pred),
                        not_(success_action_pred),
                        not_(recovered_pred),
                    )
                )

        stmt = (
            select(AuditLog, Profile.email.label("actor_email"))
            .outerjoin(Profile, AuditLog.actor_user_id == Profile.id)
            .where(*filters)
            .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
        )

        total_stmt = select(func.count(AuditLog.id)).where(*filters)
        total = int((await self.session.execute(total_stmt)).scalar_one() or 0)
        offset = (page - 1) * page_size
        rows = (await self.session.execute(stmt.offset(offset).limit(page_size))).all()
        items = [self._to_item(log, actor_email) for log, actor_email in rows]

        summary = await self._compute_summary(ctx)
        return AuditLogListResponse(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            summary=summary,
        )

    async def get_audit_log(self, ctx: CurrentContext, audit_id: UUID) -> AuditLogItem:
        await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)
        stmt = (
            select(AuditLog, Profile.email.label("actor_email"))
            .outerjoin(Profile, AuditLog.actor_user_id == Profile.id)
            .where(AuditLog.organization_id == ctx.organization_id, AuditLog.id == audit_id)
        )
        row = (await self.session.execute(stmt)).one_or_none()
        if row is None:
            raise NotFoundError("Audit log")
        log, actor_email = row
        if ctx.role != OrgRole.ADMIN and log.actor_user_id != ctx.user_id:
            raise AuthorizationError("You do not have permission to view this audit record.")
        return self._to_item(log, actor_email)

    async def get_workflow_audit(
        self, ctx: CurrentContext, workflow_id: UUID
    ) -> list[AuditLogItem]:
        await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)
        run = (
            await self.session.execute(
                select(WorkflowRun).where(
                    WorkflowRun.organization_id == ctx.organization_id,
                    WorkflowRun.id == workflow_id,
                )
            )
        ).scalar_one_or_none()
        if run is None:
            raise NotFoundError("Workflow")
        if ctx.role != OrgRole.ADMIN and run.initiated_by != ctx.user_id:
            raise AuthorizationError(
                "Only organization ADMINs or the workflow initiator may inspect its audit timeline."
            )

        stmt = (
            select(AuditLog, Profile.email.label("actor_email"))
            .outerjoin(Profile, AuditLog.actor_user_id == Profile.id)
            .where(
                AuditLog.organization_id == ctx.organization_id,
                AuditLog.resource_type == "workflow_run",
                AuditLog.resource_id == str(workflow_id),
            )
            .order_by(AuditLog.created_at.asc(), AuditLog.id.asc())
            .limit(200)
        )
        rows = (await self.session.execute(stmt)).all()
        return [self._to_item(log, actor_email) for log, actor_email in rows]

    async def get_workflow_insights(self, ctx: CurrentContext) -> dict[str, Any]:
        await set_rls_tenant_context(self.session, ctx.user_id, ctx.organization_id)
        stmt = (
            select(WorkflowRun)
            .where(WorkflowRun.organization_id == ctx.organization_id)
            .order_by(WorkflowRun.created_at.desc())
            .limit(500)
        )
        runs = list((await self.session.execute(stmt)).scalars().all())

        production_runs: list[WorkflowRun] = []
        simulated_runs: list[WorkflowRun] = []
        for r in runs:
            rec = r.recovery_metadata_json or {}
            if isinstance(rec, dict) and rec.get("simulated_fault"):
                simulated_runs.append(r)
            else:
                production_runs.append(r)

        def _summarize(subset: list[WorkflowRun]) -> dict[str, Any]:
            executed = [
                r
                for r in subset
                if r.status in ("completed", "partially_completed", "failed", "interrupted")
            ]
            completed = [r for r in executed if r.status == "completed"]
            recovered = [
                r
                for r in executed
                if isinstance(r.recovery_metadata_json, dict)
                and r.recovery_metadata_json.get("recovered") is True
            ]
            had_fault = [
                r
                for r in executed
                if isinstance(r.recovery_metadata_json, dict)
                and (
                    int(r.recovery_metadata_json.get("retry_attempts") or 0) > 0
                    or int(r.recovery_metadata_json.get("fallback_count") or 0) > 0
                    or r.recovery_metadata_json.get("resumed_from_checkpoint") is True
                    or r.status in ("failed", "interrupted")
                )
            ]
            exec_durations = [
                int(r.execution_duration_ms)
                for r in executed
                if r.execution_duration_ms is not None
            ]
            plan_durations = [
                int(r.planning_latency_ms) for r in subset if r.planning_latency_ms is not None
            ]
            total_retries = sum(
                int((r.recovery_metadata_json or {}).get("retry_attempts") or 0) for r in executed
            )
            total_checkpoints = sum(
                int((r.recovery_metadata_json or {}).get("checkpoint_reuse_count") or 0)
                for r in executed
            )
            return {
                "total_workflows": len(subset),
                "executed_workflows": len(executed),
                "completed_workflows": len(completed),
                "success_rate_pct": round((len(completed) / len(executed)) * 100, 1)
                if executed
                else None,
                "recovered_workflows": len(recovered),
                "recovery_success_rate_pct": round((len(recovered) / len(had_fault)) * 100, 1)
                if had_fault
                else None,
                "median_execution_ms": int(median(exec_durations)) if exec_durations else None,
                "median_planning_ms": int(median(plan_durations)) if plan_durations else None,
                "total_retry_attempts": total_retries,
                "total_checkpoint_reuses": total_checkpoints,
            }

        return {
            "standard_workflows": _summarize(production_runs),
            "simulated_fault_experiments": _summarize(simulated_runs),
            "sample_window_limit": 500,
            "definitions": {
                "success_rate": "completed_workflows / executed_workflows (excludes planned, cancelled, rejected, expired, and active running)",
                "recovery_rate": "recovered_workflows / faulted_executed_workflows",
                "median_execution_ms": "Median wall-clock execution duration across executed workflows in the sample window",
                "median_planning_ms": "Median planning duration across workflows in the sample window",
            },
        }

    async def _compute_summary(self, ctx: CurrentContext) -> AuditLogSummary:
        filters = [AuditLog.organization_id == ctx.organization_id]
        if ctx.role != OrgRole.ADMIN:
            filters.append(AuditLog.actor_user_id == ctx.user_id)
        rows = (
            await self.session.execute(
                select(AuditLog.action, func.count(AuditLog.id))
                .where(*filters)
                .group_by(AuditLog.action)
            )
        ).all()
        total = 0
        success = 0
        failure = 0
        recovery = 0
        for action, cnt in rows:
            n = int(cnt or 0)
            total += n
            out = derive_audit_outcome(action, None)
            if out == "success":
                success += n
            elif out == "failure":
                failure += n
            if action in RECOVERY_ACTIONS:
                recovery += n
        return AuditLogSummary(
            total_events=total,
            success_count=success,
            failure_count=failure,
            recovery_count=recovery,
        )

    @staticmethod
    def _to_item(log: AuditLog, actor_email: str | None) -> AuditLogItem:
        return AuditLogItem(
            id=log.id,
            organization_id=log.organization_id,
            actor_user_id=log.actor_user_id,
            actor_email=actor_email,
            action=log.action,
            resource_type=log.resource_type,
            resource_id=log.resource_id,
            correlation_id=log.correlation_id,
            outcome=derive_audit_outcome(log.action, log.metadata_json),
            metadata=sanitize_audit_metadata(log.metadata_json),
            created_at=log.created_at,
        )
