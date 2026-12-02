from datetime import datetime
from uuid import UUID

from app.models.commerce import Customer, Transaction, TransactionItem
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

TRANSACTION_SORT_COLUMNS = {
    "occurred_at": Transaction.occurred_at,
    "amount_cents": Transaction.amount_cents,
    "status": Transaction.status,
    "reference": Transaction.reference,
    "payment_gateway": Transaction.payment_gateway,
}


class TransactionRepository:
    """Tenant-isolated queries for transactions, items, and lifecycle events."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_transactions(
        self,
        organization_id: UUID,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        status: str | None = None,
        payment_method: str | None = None,
        payment_gateway: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        sort_by: str = "occurred_at",
        sort_order: str = "desc",
    ) -> tuple[list[dict[str, object]], int]:
        filters = [Transaction.organization_id == organization_id]

        if status:
            filters.append(Transaction.status == status)
        if payment_method:
            filters.append(Transaction.payment_method == payment_method)
        if payment_gateway:
            filters.append(Transaction.payment_gateway == payment_gateway)
        if start_date:
            filters.append(Transaction.occurred_at >= start_date)
        if end_date:
            filters.append(Transaction.occurred_at <= end_date)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Transaction.reference.ilike(pattern),
                    Customer.name.ilike(pattern),
                    Customer.email.ilike(pattern),
                    Transaction.failure_reason.ilike(pattern),
                )
            )

        count_stmt = (
            select(func.count(Transaction.id))
            .select_from(Transaction)
            .join(
                Customer,
                (Customer.id == Transaction.customer_id)
                & (Customer.organization_id == Transaction.organization_id),
            )
            .where(*filters)
        )
        total_items = int((await self.session.execute(count_stmt)).scalar_one() or 0)

        sort_col = TRANSACTION_SORT_COLUMNS[sort_by]
        order_expr = sort_col.desc() if sort_order == "desc" else sort_col.asc()

        stmt = (
            select(
                Transaction.id,
                Transaction.reference,
                Transaction.customer_id,
                Customer.name.label("customer_name"),
                Customer.email.label("customer_email"),
                Transaction.status,
                Transaction.amount_cents,
                Transaction.currency,
                Transaction.payment_method,
                Transaction.payment_gateway,
                Transaction.failure_code,
                Transaction.failure_reason,
                Transaction.occurred_at,
            )
            .join(
                Customer,
                (Customer.id == Transaction.customer_id)
                & (Customer.organization_id == Transaction.organization_id),
            )
            .where(*filters)
            .order_by(order_expr, Transaction.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        rows = (await self.session.execute(stmt)).all()
        items = [
            {
                "id": row.id,
                "reference": row.reference,
                "customer_id": row.customer_id,
                "customer_name": row.customer_name,
                "customer_email": row.customer_email,
                "status": row.status,
                "amount_cents": int(row.amount_cents),
                "currency": row.currency,
                "payment_method": row.payment_method,
                "payment_gateway": row.payment_gateway,
                "failure_code": row.failure_code,
                "failure_reason": row.failure_reason,
                "occurred_at": row.occurred_at,
            }
            for row in rows
        ]
        return items, total_items

    async def get_transaction_detail(
        self, organization_id: UUID, transaction_id: UUID
    ) -> Transaction | None:
        stmt = (
            select(Transaction)
            .options(
                selectinload(Transaction.customer),
                selectinload(Transaction.items).selectinload(TransactionItem.product),
                selectinload(Transaction.events),
            )
            .where(
                Transaction.organization_id == organization_id,
                Transaction.id == transaction_id,
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
