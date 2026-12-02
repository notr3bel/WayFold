from uuid import UUID

from app.models.commerce import Customer, Transaction
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession


class CustomerRepository:
    """Tenant-isolated queries for customers and customer purchase history."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_customers(
        self,
        organization_id: UUID,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        status: str | None = None,
    ) -> tuple[list[dict[str, object]], int]:
        filters = [Customer.organization_id == organization_id]
        if status:
            filters.append(Customer.status == status)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Customer.name.ilike(pattern),
                    Customer.email.ilike(pattern),
                    Customer.company.ilike(pattern),
                )
            )

        count_stmt = select(func.count(Customer.id)).where(*filters)
        total_items = int((await self.session.execute(count_stmt)).scalar_one() or 0)

        tx_agg = (
            select(
                Transaction.customer_id.label("customer_id"),
                func.count(Transaction.id).label("transaction_count"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "succeeded", Transaction.amount_cents),
                            else_=0,
                        )
                    ),
                    0,
                ).label("total_spent_cents"),
                func.max(Transaction.occurred_at).label("last_transaction_at"),
            )
            .where(Transaction.organization_id == organization_id)
            .group_by(Transaction.customer_id)
            .subquery()
        )

        stmt = (
            select(
                Customer.id,
                Customer.name,
                Customer.email,
                Customer.company,
                Customer.segment,
                Customer.country,
                Customer.status,
                Customer.created_at,
                func.coalesce(tx_agg.c.transaction_count, 0).label("transaction_count"),
                func.coalesce(tx_agg.c.total_spent_cents, 0).label("total_spent_cents"),
                tx_agg.c.last_transaction_at,
            )
            .outerjoin(tx_agg, tx_agg.c.customer_id == Customer.id)
            .where(*filters)
            .order_by(
                func.coalesce(tx_agg.c.total_spent_cents, 0).desc(),
                Customer.name.asc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        rows = (await self.session.execute(stmt)).all()
        items = [
            {
                "id": row.id,
                "name": row.name,
                "email": row.email,
                "company": row.company,
                "segment": row.segment,
                "country": row.country,
                "status": row.status,
                "created_at": row.created_at,
                "transaction_count": int(row.transaction_count or 0),
                "total_spent_cents": int(row.total_spent_cents or 0),
                "last_transaction_at": row.last_transaction_at,
            }
            for row in rows
        ]
        return items, total_items

    async def get_customer_detail(
        self, organization_id: UUID, customer_id: UUID
    ) -> dict[str, object] | None:
        cust_stmt = select(Customer).where(
            Customer.organization_id == organization_id,
            Customer.id == customer_id,
        )
        customer = (await self.session.execute(cust_stmt)).scalar_one_or_none()
        if customer is None:
            return None

        stats_stmt = select(
            func.count(Transaction.id).label("total_transactions"),
            func.coalesce(func.sum(case((Transaction.status == "succeeded", 1), else_=0)), 0).label(
                "succeeded_transactions"
            ),
            func.coalesce(func.sum(case((Transaction.status == "failed", 1), else_=0)), 0).label(
                "failed_transactions"
            ),
            func.coalesce(
                func.sum(
                    case(
                        (Transaction.status == "succeeded", Transaction.amount_cents),
                        else_=0,
                    )
                ),
                0,
            ).label("total_spent_cents"),
        ).where(
            Transaction.organization_id == organization_id,
            Transaction.customer_id == customer_id,
        )
        stats_row = (await self.session.execute(stats_stmt)).one()

        recent_stmt = (
            select(Transaction)
            .where(
                Transaction.organization_id == organization_id,
                Transaction.customer_id == customer_id,
            )
            .order_by(Transaction.occurred_at.desc())
            .limit(25)
        )
        recent_txs = (await self.session.execute(recent_stmt)).scalars().all()

        total_tx = int(stats_row.total_transactions or 0)
        succeeded_tx = int(stats_row.succeeded_transactions or 0)
        total_spent = int(stats_row.total_spent_cents or 0)
        avg_order = total_spent // succeeded_tx if succeeded_tx > 0 else 0

        return {
            "customer": customer,
            "stats": {
                "total_transactions": total_tx,
                "succeeded_transactions": succeeded_tx,
                "failed_transactions": int(stats_row.failed_transactions or 0),
                "total_spent_cents": total_spent,
                "average_order_cents": avg_order,
                "currency": "USD",
            },
            "recent_transactions": recent_txs,
        }
