from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.db.base import utc_now
from app.models.operations import WorkflowRun
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class ExecutionClaim:
    workflow_id: UUID
    organization_id: UUID
    owner_id: str
    generation: int
    attempt_id: UUID
    lease_expires_at: datetime


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)


def is_lease_expired(run: WorkflowRun, *, now: datetime | None = None) -> bool:
    """Return True when a running/recovering workflow has an expired execution lease."""
    if run.status not in ("running", "recovering"):
        return False
    if run.lease_expires_at is None:
        return True
    ref = now or utc_now()
    return _as_utc(run.lease_expires_at) < _as_utc(ref)


async def claim_workflow_execution(
    session: AsyncSession,
    *,
    workflow_id: UUID,
    organization_id: UUID,
    owner_id: str,
    attempt_id: UUID,
    idempotency_key: str | None,
    lease_seconds: int,
    allow_resume: bool = False,
    now: datetime | None = None,
) -> ExecutionClaim | None:
    """Atomically claim workflow execution ownership using conditional UPDATE + generation fencing."""
    ts = now or utc_now()
    lease_until = ts + timedelta(seconds=lease_seconds)

    if allow_resume:
        eligible_condition = or_(
            WorkflowRun.status.in_(
                ("planned", "awaiting_approval", "interrupted", "failed", "partially_completed")
            ),
            (
                WorkflowRun.status.in_(("running", "recovering"))
                & or_(
                    WorkflowRun.lease_expires_at.is_(None),
                    WorkflowRun.lease_expires_at < ts,
                )
            ),
        )
        target_status = "recovering"
    else:
        eligible_condition = WorkflowRun.status.in_(("planned", "awaiting_approval"))
        target_status = "running"

    values: dict[str, object] = {
        "status": target_status,
        "execution_attempt_id": attempt_id,
        "execution_owner": owner_id,
        "execution_generation": WorkflowRun.execution_generation + 1,
        "lease_expires_at": lease_until,
        "last_heartbeat_at": ts,
        "updated_at": ts,
    }
    if not allow_resume:
        values["started_at"] = ts
        if idempotency_key is not None:
            values["idempotency_key"] = idempotency_key

    stmt = (
        update(WorkflowRun)
        .where(
            WorkflowRun.id == workflow_id,
            WorkflowRun.organization_id == organization_id,
            eligible_condition,
        )
        .values(**values)
    )
    res = await session.execute(stmt)
    if getattr(res, "rowcount", 0) != 1:
        return None

    gen_stmt = select(WorkflowRun.execution_generation).where(
        WorkflowRun.id == workflow_id,
        WorkflowRun.organization_id == organization_id,
        WorkflowRun.execution_owner == owner_id,
        WorkflowRun.execution_attempt_id == attempt_id,
    )
    generation = (await session.execute(gen_stmt)).scalar_one_or_none()
    if generation is None:
        return None

    return ExecutionClaim(
        workflow_id=workflow_id,
        organization_id=organization_id,
        owner_id=owner_id,
        generation=int(generation),
        attempt_id=attempt_id,
        lease_expires_at=lease_until,
    )


async def renew_execution_lease(
    session: AsyncSession,
    claim: ExecutionClaim,
    *,
    lease_seconds: int,
    now: datetime | None = None,
) -> bool:
    """Renew lease only if this owner/generation still holds the active claim."""
    ts = now or utc_now()
    lease_until = ts + timedelta(seconds=lease_seconds)
    stmt = (
        update(WorkflowRun)
        .where(
            WorkflowRun.id == claim.workflow_id,
            WorkflowRun.organization_id == claim.organization_id,
            WorkflowRun.execution_owner == claim.owner_id,
            WorkflowRun.execution_generation == claim.generation,
            WorkflowRun.status.in_(("running", "recovering")),
        )
        .values(
            lease_expires_at=lease_until,
            last_heartbeat_at=ts,
            updated_at=ts,
        )
    )
    res = await session.execute(stmt)
    return getattr(res, "rowcount", 0) == 1


async def verify_claim_ownership(session: AsyncSession, claim: ExecutionClaim) -> bool:
    """Verify the caller's execution_owner and execution_generation are still authoritative."""
    stmt = select(WorkflowRun.execution_generation, WorkflowRun.execution_owner).where(
        WorkflowRun.id == claim.workflow_id,
        WorkflowRun.organization_id == claim.organization_id,
    )
    row = (await session.execute(stmt)).one_or_none()
    if row is None:
        return False
    return int(row[0]) == claim.generation and row[1] == claim.owner_id
