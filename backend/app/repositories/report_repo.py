from datetime import datetime
from uuid import UUID

from app.models.commerce import Customer, Transaction
from app.models.operations import Report
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession


class ReportRepository:
    """Tenant-isolated queries for analytical reports and CSV exports."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_summary(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime,
    ) -> dict[str, object]:
        totals_stmt = select(
            func.coalesce(
                func.sum(
                    case(
                        (Transaction.status == "succeeded", Transaction.amount_cents),
                        else_=0,
                    )
                ),
                0,
            ).label("total_revenue_cents"),
            func.coalesce(
                func.sum(
                    case(
                        (Transaction.status == "refunded", Transaction.amount_cents),
                        else_=0,
                    )
                ),
                0,
            ).label("refunded_cents"),
            func.count(Transaction.id).label("total_transactions"),
            func.coalesce(func.sum(case((Transaction.status == "succeeded", 1), else_=0)), 0).label(
                "succeeded_transactions"
            ),
        ).where(
            Transaction.organization_id == organization_id,
            Transaction.occurred_at >= start_date,
            Transaction.occurred_at <= end_date,
        )
        totals = (await self.session.execute(totals_stmt)).one()

        gateway_stmt = (
            select(
                Transaction.payment_gateway,
                func.count(Transaction.id).label("total_transactions"),
                func.coalesce(
                    func.sum(case((Transaction.status == "succeeded", 1), else_=0)), 0
                ).label("succeeded_transactions"),
                func.coalesce(
                    func.sum(case((Transaction.status == "failed", 1), else_=0)), 0
                ).label("failed_transactions"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "succeeded", Transaction.amount_cents),
                            else_=0,
                        )
                    ),
                    0,
                ).label("revenue_cents"),
            )
            .where(
                Transaction.organization_id == organization_id,
                Transaction.occurred_at >= start_date,
                Transaction.occurred_at <= end_date,
            )
            .group_by(Transaction.payment_gateway)
            .order_by(func.count(Transaction.id).desc())
        )
        gateway_rows = (await self.session.execute(gateway_stmt)).all()

        method_stmt = (
            select(
                Transaction.payment_method,
                func.count(Transaction.id).label("total_transactions"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "succeeded", Transaction.amount_cents),
                            else_=0,
                        )
                    ),
                    0,
                ).label("revenue_cents"),
            )
            .where(
                Transaction.organization_id == organization_id,
                Transaction.occurred_at >= start_date,
                Transaction.occurred_at <= end_date,
            )
            .group_by(Transaction.payment_method)
            .order_by(func.count(Transaction.id).desc())
        )
        method_rows = (await self.session.execute(method_stmt)).all()

        total_rev = int(totals.total_revenue_cents or 0)
        refunded = int(totals.refunded_cents or 0)
        total_tx = int(totals.total_transactions or 0)
        succeeded_tx = int(totals.succeeded_transactions or 0)
        success_rate_bps = (succeeded_tx * 10_000) // total_tx if total_tx > 0 else 0

        return {
            "period_start": start_date,
            "period_end": end_date,
            "total_revenue_cents": total_rev,
            "refunded_cents": refunded,
            "net_revenue_cents": total_rev - refunded,
            "total_transactions": total_tx,
            "success_rate_bps": success_rate_bps,
            "by_gateway": [
                {
                    "payment_gateway": str(r.payment_gateway),
                    "total_transactions": int(r.total_transactions or 0),
                    "succeeded_transactions": int(r.succeeded_transactions or 0),
                    "failed_transactions": int(r.failed_transactions or 0),
                    "revenue_cents": int(r.revenue_cents or 0),
                }
                for r in gateway_rows
            ],
            "by_payment_method": [
                {
                    "payment_method": str(r.payment_method),
                    "total_transactions": int(r.total_transactions or 0),
                    "revenue_cents": int(r.revenue_cents or 0),
                }
                for r in method_rows
            ],
        }

    async def create_report(self, report: Report) -> Report:
        self.session.add(report)
        await self.session.flush()
        return report

    async def list_reports(self, organization_id: UUID, limit: int = 20) -> list[Report]:
        stmt = (
            select(Report)
            .where(Report.organization_id == organization_id)
            .order_by(Report.created_at.desc())
            .limit(limit)
        )
        return list((await self.session.execute(stmt)).scalars().all())

    async def get_export_rows(
        self,
        organization_id: UUID,
        start_date: datetime,
        end_date: datetime,
        limit: int = 5000,
    ) -> list[dict[str, object]]:
        stmt = (
            select(
                Transaction.reference,
                Transaction.occurred_at,
                Customer.name.label("customer_name"),
                Customer.email.label("customer_email"),
                Transaction.status,
                Transaction.amount_cents,
                Transaction.currency,
                Transaction.payment_method,
                Transaction.payment_gateway,
                Transaction.failure_code,
                Transaction.failure_reason,
            )
            .join(
                Customer,
                (Customer.id == Transaction.customer_id)
                & (Customer.organization_id == Transaction.organization_id),
            )
            .where(
                Transaction.organization_id == organization_id,
                Transaction.occurred_at >= start_date,
                Transaction.occurred_at <= end_date,
            )
            .order_by(Transaction.occurred_at.desc())
            .limit(limit)
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            {
                "reference": row.reference,
                "occurred_at": row.occurred_at.isoformat(),
                "customer_name": row.customer_name,
                "customer_email": row.customer_email,
                "status": row.status,
                "amount_cents": int(row.amount_cents),
                "currency": row.currency,
                "payment_method": row.payment_method,
                "payment_gateway": row.payment_gateway,
                "failure_code": row.failure_code or "",
                "failure_reason": row.failure_reason or "",
            }
            for row in rows
        ]
