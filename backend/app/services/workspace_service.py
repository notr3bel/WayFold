import csv
import io
import math
from datetime import datetime
from uuid import UUID

from app.core.exceptions import BadRequestError, NotFoundError
from app.core.security import sanitize_csv_cell
from app.models.operations import Report
from app.repositories.customer_repo import CustomerRepository
from app.repositories.product_repo import ProductRepository
from app.repositories.report_repo import ReportRepository
from app.repositories.transaction_repo import TRANSACTION_SORT_COLUMNS, TransactionRepository
from app.schemas.common import PaginatedResponse, PaginationMeta
from app.schemas.customers import (
    CustomerDetailResponse,
    CustomerListItem,
    CustomerStats,
    CustomerTransactionSummary,
)
from app.schemas.products import ProductDetailResponse, ProductListItem, ProductPerformance
from app.schemas.reports import (
    ReportGenerateRequest,
    ReportRecordResponse,
    ReportSummaryResponse,
)
from app.schemas.transactions import (
    TransactionDetailResponse,
    TransactionEventDetail,
    TransactionItemDetail,
    TransactionListItem,
)
from app.services.dashboard_service import resolve_date_range


def _pagination_meta(page: int, page_size: int, total_items: int) -> PaginationMeta:
    total_pages = math.ceil(total_items / page_size) if total_items > 0 else 0
    return PaginationMeta(
        page=page,
        page_size=page_size,
        total_items=total_items,
        total_pages=total_pages,
    )


class TransactionService:
    def __init__(self, repo: TransactionRepository) -> None:
        self.repo = repo

    async def list_transactions(
        self,
        organization_id: UUID,
        *,
        page: int = 1,
        page_size: int = 25,
        search: str | None = None,
        status: str | None = None,
        payment_method: str | None = None,
        payment_gateway: str | None = None,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
        sort_by: str = "occurred_at",
        sort_order: str = "desc",
    ) -> PaginatedResponse[TransactionListItem]:
        if sort_by not in TRANSACTION_SORT_COLUMNS:
            raise BadRequestError(f"Unsupported sort_by field: {sort_by}")
        if sort_order not in ("asc", "desc"):
            raise BadRequestError("sort_order must be 'asc' or 'desc'")
        if start_date and end_date and start_date > end_date:
            raise BadRequestError("start_date must be earlier than or equal to end_date")

        items, total_items = await self.repo.list_transactions(
            organization_id,
            page=page,
            page_size=page_size,
            search=search,
            status=status,
            payment_method=payment_method,
            payment_gateway=payment_gateway,
            start_date=start_date,
            end_date=end_date,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        return PaginatedResponse(
            items=[TransactionListItem(**row) for row in items],  # type: ignore[arg-type]
            pagination=_pagination_meta(page, page_size, total_items),
        )

    async def get_transaction(
        self, organization_id: UUID, transaction_id: UUID
    ) -> TransactionDetailResponse:
        tx = await self.repo.get_transaction_detail(organization_id, transaction_id)
        if tx is None:
            raise NotFoundError("Transaction")

        return TransactionDetailResponse(
            id=tx.id,
            reference=tx.reference,
            customer_id=tx.customer_id,
            customer_name=tx.customer.name,
            customer_email=tx.customer.email,
            status=tx.status,
            amount_cents=tx.amount_cents,
            currency=tx.currency,
            payment_method=tx.payment_method,
            payment_gateway=tx.payment_gateway,
            failure_code=tx.failure_code,
            failure_reason=tx.failure_reason,
            occurred_at=tx.occurred_at,
            items=[
                TransactionItemDetail(
                    id=item.id,
                    product_id=item.product_id,
                    product_sku=item.product.sku,
                    product_name=item.product.name,
                    quantity=item.quantity,
                    unit_price_cents=item.unit_price_cents,
                    total_cents=item.total_cents,
                )
                for item in tx.items
            ],
            events=[
                TransactionEventDetail(
                    id=ev.id,
                    event_type=ev.event_type,
                    status=ev.status,
                    gateway=ev.gateway,
                    latency_ms=ev.latency_ms,
                    message=ev.message,
                    metadata_json=ev.metadata_json,
                    occurred_at=ev.occurred_at,
                )
                for ev in tx.events
            ],
        )


class CustomerService:
    def __init__(self, repo: CustomerRepository) -> None:
        self.repo = repo

    async def list_customers(
        self,
        organization_id: UUID,
        *,
        page: int = 1,
        page_size: int = 25,
        search: str | None = None,
        status: str | None = None,
    ) -> PaginatedResponse[CustomerListItem]:
        items, total_items = await self.repo.list_customers(
            organization_id,
            page=page,
            page_size=page_size,
            search=search,
            status=status,
        )
        return PaginatedResponse(
            items=[CustomerListItem(**row) for row in items],  # type: ignore[arg-type]
            pagination=_pagination_meta(page, page_size, total_items),
        )

    async def get_customer(
        self, organization_id: UUID, customer_id: UUID
    ) -> CustomerDetailResponse:
        detail = await self.repo.get_customer_detail(organization_id, customer_id)
        if detail is None:
            raise NotFoundError("Customer")

        customer = detail["customer"]
        stats = detail["stats"]
        recent_txs = detail["recent_transactions"]

        return CustomerDetailResponse(
            id=customer.id,  # type: ignore[attr-defined]
            name=customer.name,  # type: ignore[attr-defined]
            email=customer.email,  # type: ignore[attr-defined]
            company=customer.company,  # type: ignore[attr-defined]
            segment=customer.segment,  # type: ignore[attr-defined]
            country=customer.country,  # type: ignore[attr-defined]
            status=customer.status,  # type: ignore[attr-defined]
            created_at=customer.created_at,  # type: ignore[attr-defined]
            stats=CustomerStats(**stats),  # type: ignore[arg-type]
            recent_transactions=[
                CustomerTransactionSummary(
                    id=tx.id,
                    reference=tx.reference,
                    status=tx.status,
                    amount_cents=tx.amount_cents,
                    currency=tx.currency,
                    payment_method=tx.payment_method,
                    payment_gateway=tx.payment_gateway,
                    occurred_at=tx.occurred_at,
                )
                for tx in recent_txs  # type: ignore[attr-defined]
            ],
        )


class ProductService:
    def __init__(self, repo: ProductRepository) -> None:
        self.repo = repo

    async def list_products(
        self,
        organization_id: UUID,
        *,
        page: int = 1,
        page_size: int = 25,
        search: str | None = None,
        category: str | None = None,
    ) -> PaginatedResponse[ProductListItem]:
        items, total_items = await self.repo.list_products(
            organization_id,
            page=page,
            page_size=page_size,
            search=search,
            category=category,
        )
        return PaginatedResponse(
            items=[ProductListItem(**row) for row in items],  # type: ignore[arg-type]
            pagination=_pagination_meta(page, page_size, total_items),
        )

    async def get_product(self, organization_id: UUID, product_id: UUID) -> ProductDetailResponse:
        detail = await self.repo.get_product_detail(organization_id, product_id)
        if detail is None:
            raise NotFoundError("Product")

        product = detail["product"]
        perf = detail["performance"]
        return ProductDetailResponse(
            id=product.id,  # type: ignore[attr-defined]
            sku=product.sku,  # type: ignore[attr-defined]
            name=product.name,  # type: ignore[attr-defined]
            category=product.category,  # type: ignore[attr-defined]
            description=product.description,  # type: ignore[attr-defined]
            unit_price_cents=product.unit_price_cents,  # type: ignore[attr-defined]
            currency=product.currency,  # type: ignore[attr-defined]
            is_active=product.is_active,  # type: ignore[attr-defined]
            created_at=product.created_at,  # type: ignore[attr-defined]
            performance=ProductPerformance(**perf),  # type: ignore[arg-type]
        )


class ReportService:
    def __init__(self, repo: ReportRepository) -> None:
        self.repo = repo

    async def get_summary(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> ReportSummaryResponse:
        period_start, period_end = resolve_date_range(start_date, end_date, default_days=30)
        data = await self.repo.get_summary(organization_id, period_start, period_end)
        return ReportSummaryResponse(**data)  # type: ignore[arg-type]

    async def generate_report(
        self,
        organization_id: UUID,
        user_id: UUID,
        payload: ReportGenerateRequest,
    ) -> ReportRecordResponse:
        period_start, period_end = resolve_date_range(
            payload.start_date, payload.end_date, default_days=30
        )
        summary = await self.repo.get_summary(organization_id, period_start, period_end)
        serializable_summary = {
            "total_revenue_cents": summary["total_revenue_cents"],
            "refunded_cents": summary["refunded_cents"],
            "net_revenue_cents": summary["net_revenue_cents"],
            "total_transactions": summary["total_transactions"],
            "success_rate_bps": summary["success_rate_bps"],
            "by_gateway": summary["by_gateway"],
            "by_payment_method": summary["by_payment_method"],
        }

        report = Report(
            organization_id=organization_id,
            created_by=user_id,
            title=payload.title.strip(),
            report_type=payload.report_type,
            period_start=period_start,
            period_end=period_end,
            summary_json=serializable_summary,
        )
        saved = await self.repo.create_report(report)
        return ReportRecordResponse(
            id=saved.id,
            title=saved.title,
            report_type=saved.report_type,
            period_start=saved.period_start,
            period_end=saved.period_end,
            summary_json=saved.summary_json,
            created_at=saved.created_at,
        )

    async def list_reports(self, organization_id: UUID) -> list[ReportRecordResponse]:
        reports = await self.repo.list_reports(organization_id)
        return [
            ReportRecordResponse(
                id=r.id,
                title=r.title,
                report_type=r.report_type,
                period_start=r.period_start,
                period_end=r.period_end,
                summary_json=r.summary_json,
                created_at=r.created_at,
            )
            for r in reports
        ]

    async def export_csv(
        self,
        organization_id: UUID,
        start_date: datetime | None = None,
        end_date: datetime | None = None,
    ) -> str:
        period_start, period_end = resolve_date_range(start_date, end_date, default_days=30)
        rows = await self.repo.get_export_rows(organization_id, period_start, period_end)

        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(
            [
                "Reference",
                "Occurred At (UTC)",
                "Customer Name",
                "Customer Email",
                "Status",
                "Amount (Minor Units)",
                "Currency",
                "Payment Method",
                "Payment Gateway",
                "Failure Code",
                "Failure Reason",
            ]
        )
        for row in rows:
            writer.writerow(
                [
                    sanitize_csv_cell(row["reference"]),
                    sanitize_csv_cell(row["occurred_at"]),
                    sanitize_csv_cell(row["customer_name"]),
                    sanitize_csv_cell(row["customer_email"]),
                    sanitize_csv_cell(row["status"]),
                    row["amount_cents"],
                    sanitize_csv_cell(row["currency"]),
                    sanitize_csv_cell(row["payment_method"]),
                    sanitize_csv_cell(row["payment_gateway"]),
                    sanitize_csv_cell(row["failure_code"]),
                    sanitize_csv_cell(row["failure_reason"]),
                ]
            )
        return output.getvalue()
