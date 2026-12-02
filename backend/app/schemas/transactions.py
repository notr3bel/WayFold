from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel


class TransactionListItem(BaseModel):
    id: UUID
    reference: str
    customer_id: UUID
    customer_name: str
    customer_email: str
    status: str
    amount_cents: int
    currency: str
    payment_method: str
    payment_gateway: str
    failure_code: str | None
    failure_reason: str | None
    occurred_at: datetime


class TransactionItemDetail(BaseModel):
    id: UUID
    product_id: UUID
    product_sku: str
    product_name: str
    quantity: int
    unit_price_cents: int
    total_cents: int


class TransactionEventDetail(BaseModel):
    id: UUID
    event_type: str
    status: str
    gateway: str
    latency_ms: int | None
    message: str
    metadata_json: dict[str, Any] | None
    occurred_at: datetime


class TransactionDetailResponse(TransactionListItem):
    items: list[TransactionItemDetail]
    events: list[TransactionEventDetail]
