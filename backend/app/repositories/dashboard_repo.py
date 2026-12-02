from datetime import date, datetime
from uuid import UUID

from app.models.commerce import Customer, Transaction
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession


class DashboardRepository:
    """Server-side SQL aggregation queries for the overview dashboard."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_summary_metrics(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime,
    ) -> dict[str, int]:
        stmt = select(
            func.coalesce(
                func.sum(
                    case(
                        (Transaction.status == "succeeded", Transaction.amount_cents),
                        else_=0,
                    )
                ),
                0,
            ).label("total_revenue_cents"),
            func.count(Transaction.id).label("total_transactions"),
            func.coalesce(func.sum(case((Transaction.status == "succeeded", 1), else_=0)), 0).label(
                "succeeded_transactions"
            ),
            func.coalesce(func.sum(case((Transaction.status == "failed", 1), else_=0)), 0).label(
                "failed_transactions"
            ),
            func.coalesce(func.sum(case((Transaction.status == "pending", 1), else_=0)), 0).label(
                "pending_transactions"
            ),
            func.coalesce(func.sum(case((Transaction.status == "refunded", 1), else_=0)), 0).label(
                "refunded_transactions"
            ),
            func.count(func.distinct(Transaction.customer_id)).label("active_customers"),
        ).where(
            Transaction.organization_id == organization_id,
            Transaction.occurred_at >= start_date,
            Transaction.occurred_at <= end_date,
        )

        row = (await self.session.execute(stmt)).one()
        return {
            "total_revenue_cents": int(row.total_revenue_cents or 0),
            "total_transactions": int(row.total_transactions or 0),
            "succeeded_transactions": int(row.succeeded_transactions or 0),
            "failed_transactions": int(row.failed_transactions or 0),
            "pending_transactions": int(row.pending_transactions or 0),
            "refunded_transactions": int(row.refunded_transactions or 0),
            "active_customers": int(row.active_customers or 0),
        }

    async def get_revenue_trends(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime,
    ) -> list[dict[str, object]]:
        bucket_expr = func.date(Transaction.occurred_at)
        stmt = (
            select(
                bucket_expr.label("bucket_date"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "succeeded", Transaction.amount_cents),
                            else_=0,
                        )
                    ),
                    0,
                ).label("revenue_cents"),
                func.count(Transaction.id).label("transaction_count"),
                func.coalesce(
                    func.sum(case((Transaction.status == "failed", 1), else_=0)), 0
                ).label("failed_count"),
            )
            .where(
                Transaction.organization_id == organization_id,
                Transaction.occurred_at >= start_date,
                Transaction.occurred_at <= end_date,
            )
            .group_by(bucket_expr)
            .order_by(bucket_expr.asc())
        )

        rows = (await self.session.execute(stmt)).all()
        results: list[dict[str, object]] = []
        for row in rows:
            b_date = row.bucket_date
            if isinstance(b_date, str):
                b_date = date.fromisoformat(b_date)
            results.append(
                {
                    "bucket_date": b_date,
                    "revenue_cents": int(row.revenue_cents or 0),
                    "transaction_count": int(row.transaction_count or 0),
                    "failed_count": int(row.failed_count or 0),
                }
            )
        return results

    async def get_status_distribution(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime,
    ) -> list[dict[str, object]]:
        stmt = (
            select(
                Transaction.status,
                func.count(Transaction.id).label("count"),
                func.coalesce(func.sum(Transaction.amount_cents), 0).label("amount_cents"),
            )
            .where(
                Transaction.organization_id == organization_id,
                Transaction.occurred_at >= start_date,
                Transaction.occurred_at <= end_date,
            )
            .group_by(Transaction.status)
            .order_by(func.count(Transaction.id).desc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "status": str(row.status),
                "count": int(row.count),
                "amount_cents": int(row.amount_cents or 0),
            }
            for row in rows
        ]

    async def get_recent_transactions(
        self,
        organization_id: UUID,
        limit: int = 8,
    ) -> list[dict[str, object]]:
        stmt = (
            select(
                Transaction.id,
                Transaction.reference,
                Transaction.customer_id,
                Customer.name.label("customer_name"),
                Transaction.status,
                Transaction.amount_cents,
                Transaction.currency,
                Transaction.payment_method,
                Transaction.payment_gateway,
                Transaction.occurred_at,
            )
            .join(
                Customer,
                (Customer.id == Transaction.customer_id)
                & (Customer.organization_id == Transaction.organization_id),
            )
            .where(Transaction.organization_id == organization_id)
            .order_by(Transaction.occurred_at.desc())
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "id": row.id,
                "reference": row.reference,
                "customer_id": row.customer_id,
                "customer_name": row.customer_name,
                "status": row.status,
                "amount_cents": int(row.amount_cents),
                "currency": row.currency,
                "payment_method": row.payment_method,
                "payment_gateway": row.payment_gateway,
                "occurred_at": row.occurred_at,
            }
            for row in rows
        ]

    async def get_gateway_failure_stats(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime,
    ) -> list[dict[str, object]]:
        stmt = (
            select(
                Transaction.payment_gateway,
                func.count(Transaction.id).label("total_count"),
                func.coalesce(
                    func.sum(case((Transaction.status == "failed", 1), else_=0)), 0
                ).label("failed_count"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.failure_code == "GATEWAY_TIMEOUT", 1),
                            else_=0,
                        )
                    ),
                    0,
                ).label("timeout_count"),
            )
            .where(
                Transaction.organization_id == organization_id,
                Transaction.occurred_at >= start_date,
                Transaction.occurred_at <= end_date,
            )
            .group_by(Transaction.payment_gateway)
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "payment_gateway": str(row.payment_gateway),
                "total_count": int(row.total_count or 0),
                "failed_count": int(row.failed_count or 0),
                "timeout_count": int(row.timeout_count or 0),
            }
            for row in rows
        ]
