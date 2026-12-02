from datetime import UTC, datetime, timedelta
from uuid import UUID

from app.core.exceptions import BadRequestError
from app.repositories.dashboard_repo import DashboardRepository
from app.schemas.dashboard import (
    DashboardSummaryResponse,
    OperationalAlert,
    RecentTransactionItem,
    RevenueTrendPoint,
    StatusDistributionItem,
)

MAX_DATE_RANGE_DAYS = 365


MAX_DATE_RANGE_DAYS = 365


def resolve_date_range(
    start_date: datetime | None,
    end_date: datetime | None,
    default_days: int = 30,
) -> tuple[datetime, datetime]:
    now = datetime.now(UTC)
    resolved_end = end_date or now
    resolved_start = start_date or (resolved_end - timedelta(days=default_days))
    if resolved_start > resolved_end:
        raise BadRequestError("start_date must be earlier than or equal to end_date")
    if (resolved_end - resolved_start) > timedelta(days=MAX_DATE_RANGE_DAYS):
        raise BadRequestError(f"Date range cannot exceed {MAX_DATE_RANGE_DAYS} days")
    if (resolved_end - resolved_start) > timedelta(days=MAX_DATE_RANGE_DAYS):
        raise BadRequestError(f"Date range cannot exceed {MAX_DATE_RANGE_DAYS} days")
    return resolved_start, resolved_end


class DashboardService:
    """Business logic for overview dashboard metrics and operational alerts."""

    def __init__(self, repo: DashboardRepository) -> None:
        self.repo = repo

    async def get_summary(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> DashboardSummaryResponse:
        period_start, period_end = resolve_date_range(start_date, end_date, default_days=30)
        metrics = await self.repo.get_summary_metrics(organization_id, period_start, period_end)

        total_tx = metrics["total_transactions"]
        succeeded_tx = metrics["succeeded_transactions"]
        success_rate_bps = (succeeded_tx * 10_000) // total_tx if total_tx > 0 else 0

        return DashboardSummaryResponse(
            total_revenue_cents=metrics["total_revenue_cents"],
            total_transactions=total_tx,
            succeeded_transactions=succeeded_tx,
            failed_transactions=metrics["failed_transactions"],
            pending_transactions=metrics["pending_transactions"],
            refunded_transactions=metrics["refunded_transactions"],
            success_rate_bps=success_rate_bps,
            active_customers=metrics["active_customers"],
            currency="USD",
            period_start=period_start,
            period_end=period_end,
        )

    async def get_revenue_trends(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[RevenueTrendPoint]:
        period_start, period_end = resolve_date_range(start_date, end_date, default_days=30)
        rows = await self.repo.get_revenue_trends(organization_id, period_start, period_end)
        return [RevenueTrendPoint(**row) for row in rows]  # type: ignore[arg-type]

    async def get_status_distribution(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[StatusDistributionItem]:
        period_start, period_end = resolve_date_range(start_date, end_date, default_days=30)
        rows = await self.repo.get_status_distribution(organization_id, period_start, period_end)
        return [StatusDistributionItem(**row) for row in rows]  # type: ignore[arg-type]

    async def get_recent_transactions(
        self,
        organization_id: UUID,
        limit: int = 8,
    ) -> list[RecentTransactionItem]:
        rows = await self.repo.get_recent_transactions(organization_id, limit=limit)
        return [RecentTransactionItem(**row) for row in rows]  # type: ignore[arg-type]

    async def get_operational_alerts(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> list[OperationalAlert]:
        period_start, period_end = resolve_date_range(start_date, end_date, default_days=30)
        gateway_stats = await self.repo.get_gateway_failure_stats(
            organization_id, period_start, period_end
        )

        alerts: list[OperationalAlert] = []
        for stat in gateway_stats:
            gateway = str(stat["payment_gateway"])
            total = int(stat["total_count"])  # type: ignore[arg-type]
            failed = int(stat["failed_count"])  # type: ignore[arg-type]
            timeouts = int(stat["timeout_count"])  # type: ignore[arg-type]
            if total == 0:
                continue

            failure_bps = (failed * 10_000) // total
            if timeouts >= 5 or failure_bps >= 1500:
                severity = "critical" if (timeouts >= 15 or failure_bps >= 2500) else "warning"
                pct_str = f"{failure_bps // 100}.{failure_bps % 100:02d}%"
                alerts.append(
                    OperationalAlert(
                        id=f"gateway-{gateway.lower()}",
                        severity=severity,
                        title=f"Elevated failures on {gateway}",
                        description=(
                            f"{failed} of {total} transactions failed ({pct_str}), "
                            f"including {timeouts} gateway timeout events."
                        ),
                        gateway=gateway,
                        affected_count=failed,
                    )
                )

        alerts.sort(key=lambda a: (0 if a.severity == "critical" else 1, -a.affected_count))
        return alerts
