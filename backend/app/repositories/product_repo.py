from uuid import UUID

from app.models.commerce import Product, Transaction, TransactionItem
from sqlalchemy import case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession


class ProductRepository:
    """Tenant-isolated queries for products and sales performance."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_products(
        self,
        organization_id: UUID,
        *,
        page: int,
        page_size: int,
        search: str | None = None,
        category: str | None = None,
    ) -> tuple[list[dict[str, object]], int]:
        filters = [Product.organization_id == organization_id]
        if category:
            filters.append(Product.category == category)
        if search:
            pattern = f"%{search.strip()}%"
            filters.append(
                or_(
                    Product.name.ilike(pattern),
                    Product.sku.ilike(pattern),
                    Product.category.ilike(pattern),
                )
            )

        count_stmt = select(func.count(Product.id)).where(*filters)
        total_items = int((await self.session.execute(count_stmt)).scalar_one() or 0)

        sales_agg = (
            select(
                TransactionItem.product_id.label("product_id"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "succeeded", TransactionItem.quantity),
                            else_=0,
                        )
                    ),
                    0,
                ).label("units_sold"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "succeeded", TransactionItem.total_cents),
                            else_=0,
                        )
                    ),
                    0,
                ).label("revenue_cents"),
            )
            .join(
                Transaction,
                (Transaction.id == TransactionItem.transaction_id)
                & (Transaction.organization_id == TransactionItem.organization_id),
            )
            .where(TransactionItem.organization_id == organization_id)
            .group_by(TransactionItem.product_id)
            .subquery()
        )

        stmt = (
            select(
                Product.id,
                Product.sku,
                Product.name,
                Product.category,
                Product.unit_price_cents,
                Product.currency,
                Product.is_active,
                Product.created_at,
                func.coalesce(sales_agg.c.units_sold, 0).label("units_sold"),
                func.coalesce(sales_agg.c.revenue_cents, 0).label("revenue_cents"),
            )
            .outerjoin(sales_agg, sales_agg.c.product_id == Product.id)
            .where(*filters)
            .order_by(
                func.coalesce(sales_agg.c.revenue_cents, 0).desc(),
                Product.name.asc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )

        rows = (await self.session.execute(stmt)).all()
        items = [
            {
                "id": row.id,
                "sku": row.sku,
                "name": row.name,
                "category": row.category,
                "unit_price_cents": int(row.unit_price_cents),
                "currency": row.currency,
                "is_active": bool(row.is_active),
                "created_at": row.created_at,
                "units_sold": int(row.units_sold or 0),
                "revenue_cents": int(row.revenue_cents or 0),
            }
            for row in rows
        ]
        return items, total_items

    async def get_product_detail(
        self, organization_id: UUID, product_id: UUID
    ) -> dict[str, object] | None:
        prod_stmt = select(Product).where(
            Product.organization_id == organization_id,
            Product.id == product_id,
        )
        product = (await self.session.execute(prod_stmt)).scalar_one_or_none()
        if product is None:
            return None

        perf_stmt = (
            select(
                func.count(func.distinct(TransactionItem.transaction_id)).label("total_orders"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "succeeded", TransactionItem.quantity),
                            else_=0,
                        )
                    ),
                    0,
                ).label("units_sold"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "succeeded", TransactionItem.total_cents),
                            else_=0,
                        )
                    ),
                    0,
                ).label("revenue_cents"),
                func.coalesce(
                    func.sum(
                        case(
                            (Transaction.status == "refunded", TransactionItem.quantity),
                            else_=0,
                        )
                    ),
                    0,
                ).label("refunded_units"),
            )
            .join(
                Transaction,
                (Transaction.id == TransactionItem.transaction_id)
                & (Transaction.organization_id == TransactionItem.organization_id),
            )
            .where(
                TransactionItem.organization_id == organization_id,
                TransactionItem.product_id == product_id,
            )
        )
        perf_row = (await self.session.execute(perf_stmt)).one()
        return {
            "product": product,
            "performance": {
                "total_orders": int(perf_row.total_orders or 0),
                "units_sold": int(perf_row.units_sold or 0),
                "revenue_cents": int(perf_row.revenue_cents or 0),
                "refunded_units": int(perf_row.refunded_units or 0),
                "currency": product.currency,
            },
        }
