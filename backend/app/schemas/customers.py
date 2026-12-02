from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class CustomerListItem(BaseModel):
    id: UUID
    name: str
    email: str
    company: str | None
    segment: str
    country: str
    status: str
    transaction_count: int
    total_spent_cents: int
    last_transaction_at: datetime | None
    created_at: datetime


class CustomerStats(BaseModel):
    total_transactions: int
    succeeded_transactions: int
    failed_transactions: int
    total_spent_cents: int
    average_order_cents: int
    currency: str = "USD"


class CustomerTransactionSummary(BaseModel):
    id: UUID
    reference: str
    status: str
    amount_cents: int
    currency: str
    payment_method: str
    payment_gateway: str
    occurred_at: datetime


class CustomerDetailResponse(BaseModel):
    id: UUID
    name: str
    email: str
    company: str | None
    segment: str
    country: str
    status: str
    created_at: datetime
    stats: CustomerStats
    recent_transactions: list[CustomerTransactionSummary]
