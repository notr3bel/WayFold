from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel


class DashboardSummaryResponse(BaseModel):
    total_revenue_cents: int
    total_transactions: int
    succeeded_transactions: int
    failed_transactions: int
    pending_transactions: int
    refunded_transactions: int
    success_rate_bps: int  # Basis points (e.g., 9145 = 91.45%) for exact integer representation
    active_customers: int
    currency: str = "USD"
    period_start: datetime
    period_end: datetime


class RevenueTrendPoint(BaseModel):
    bucket_date: date
    revenue_cents: int
    transaction_count: int
    failed_count: int


class StatusDistributionItem(BaseModel):
    status: str
    count: int
    amount_cents: int


class OperationalAlert(BaseModel):
    id: str
    severity: str
    title: str
    description: str
    gateway: str | None = None
    affected_count: int


class RecentTransactionItem(BaseModel):
    id: UUID
    reference: str
    customer_id: UUID
    customer_name: str
    status: str
    amount_cents: int
    currency: str
    payment_method: str
    payment_gateway: str
    occurred_at: datetime
