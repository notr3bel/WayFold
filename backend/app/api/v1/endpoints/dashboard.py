from datetime import datetime

from app.api.v1.deps import get_current_context
from app.core.security import CurrentContext
from app.db.session import get_db_session
from app.repositories.dashboard_repo import DashboardRepository
from app.schemas.dashboard import (
    DashboardSummaryResponse,
    OperationalAlert,
    RecentTransactionItem,
    RevenueTrendPoint,
    StatusDistributionItem,
)
from app.services.dashboard_service import DashboardService
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


def _get_service(session: AsyncSession = Depends(get_db_session)) -> DashboardService:
    return DashboardService(DashboardRepository(session))


@router.get("/summary", response_model=DashboardSummaryResponse)
async def get_dashboard_summary(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    service: DashboardService = Depends(_get_service),
) -> DashboardSummaryResponse:
    return await service.get_summary(ctx.organization_id, start_date=start_date, end_date=end_date)


@router.get("/revenue-trends", response_model=list[RevenueTrendPoint])
async def get_revenue_trends(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    service: DashboardService = Depends(_get_service),
) -> list[RevenueTrendPoint]:
    return await service.get_revenue_trends(
        ctx.organization_id, start_date=start_date, end_date=end_date
    )


@router.get("/status-distribution", response_model=list[StatusDistributionItem])
async def get_status_distribution(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    service: DashboardService = Depends(_get_service),
) -> list[StatusDistributionItem]:
    return await service.get_status_distribution(
        ctx.organization_id, start_date=start_date, end_date=end_date
    )


@router.get("/recent-transactions", response_model=list[RecentTransactionItem])
async def get_recent_transactions(
    limit: int = Query(default=8, ge=1, le=50),
    ctx: CurrentContext = Depends(get_current_context),
    service: DashboardService = Depends(_get_service),
) -> list[RecentTransactionItem]:
    return await service.get_recent_transactions(ctx.organization_id, limit=limit)


@router.get("/alerts", response_model=list[OperationalAlert])
async def get_operational_alerts(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    service: DashboardService = Depends(_get_service),
) -> list[OperationalAlert]:
    return await service.get_operational_alerts(
        ctx.organization_id, start_date=start_date, end_date=end_date
    )
