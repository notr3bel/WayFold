from datetime import datetime
from typing import Any
from uuid import UUID

from app.api.v1.deps import get_current_context
from app.core.security import CurrentContext
from app.db.session import get_db_session
from app.schemas.audit import AuditLogItem, AuditLogListResponse, AuditOutcome
from app.services.audit_service import AuditService
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["audit"])


def _get_audit_service(session: AsyncSession = Depends(get_db_session)) -> AuditService:
    return AuditService(session)


@router.get("/audit-logs", response_model=AuditLogListResponse)
async def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    action: str | None = Query(default=None, max_length=120),
    outcome: AuditOutcome | None = Query(default=None),
    workflow_id: UUID | None = Query(default=None),
    actor_user_id: UUID | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    service: AuditService = Depends(_get_audit_service),
) -> AuditLogListResponse:
    return await service.list_audit_logs(
        ctx,
        page=page,
        page_size=page_size,
        action=action,
        outcome=outcome,
        workflow_id=workflow_id,
        actor_user_id=actor_user_id,
        start_date=start_date,
        end_date=end_date,
    )


@router.get("/audit-logs/{audit_id}", response_model=AuditLogItem)
async def get_audit_log_detail(
    audit_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    service: AuditService = Depends(_get_audit_service),
) -> AuditLogItem:
    return await service.get_audit_log(ctx, audit_id)


@router.get("/workflows/{workflow_id}/audit", response_model=list[AuditLogItem])
async def get_workflow_audit_timeline(
    workflow_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    service: AuditService = Depends(_get_audit_service),
) -> list[AuditLogItem]:
    return await service.get_workflow_audit(ctx, workflow_id)


@router.get("/workflows/insights/summary")
async def get_workflow_insights_summary(
    ctx: CurrentContext = Depends(get_current_context),
    service: AuditService = Depends(_get_audit_service),
) -> dict[str, Any]:
    return await service.get_workflow_insights(ctx)
