from datetime import datetime

from app.api.v1.deps import get_current_context, require_roles
from app.core.security import CurrentContext, OrgRole
from app.db.session import get_db_session
from app.repositories.report_repo import ReportRepository
from app.schemas.reports import (
    ReportGenerateRequest,
    ReportRecordResponse,
    ReportSummaryResponse,
)
from app.services.workspace_service import ReportService
from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/reports", tags=["reports"])


def _get_service(session: AsyncSession = Depends(get_db_session)) -> ReportService:
    return ReportService(ReportRepository(session))


@router.get("/summary", response_model=ReportSummaryResponse)
async def get_report_summary(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    service: ReportService = Depends(_get_service),
) -> ReportSummaryResponse:
    return await service.get_summary(ctx.organization_id, start_date=start_date, end_date=end_date)


@router.get("", response_model=list[ReportRecordResponse])
async def list_reports(
    ctx: CurrentContext = Depends(get_current_context),
    service: ReportService = Depends(_get_service),
) -> list[ReportRecordResponse]:
    return await service.list_reports(ctx.organization_id)


@router.post("", response_model=ReportRecordResponse, status_code=status.HTTP_201_CREATED)
async def generate_report(
    payload: ReportGenerateRequest,
    ctx: CurrentContext = Depends(require_roles(OrgRole.ADMIN, OrgRole.OPERATOR, OrgRole.ANALYST)),
    service: ReportService = Depends(_get_service),
) -> ReportRecordResponse:
    return await service.generate_report(ctx.organization_id, ctx.user_id, payload)


@router.get("/export.csv")
async def export_reports_csv(
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    ctx: CurrentContext = Depends(require_roles(OrgRole.ADMIN, OrgRole.OPERATOR, OrgRole.ANALYST)),
    service: ReportService = Depends(_get_service),
) -> Response:
    csv_content = await service.export_csv(
        ctx.organization_id, start_date=start_date, end_date=end_date
    )
    return Response(
        content=csv_content,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="wayfold-transactions-export.csv"',
            "Cache-Control": "no-store",
        },
    )
