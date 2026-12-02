from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class GatewayBreakdownItem(BaseModel):
    payment_gateway: str
    total_transactions: int
    succeeded_transactions: int
    failed_transactions: int
    revenue_cents: int


class PaymentMethodBreakdownItem(BaseModel):
    payment_method: str
    total_transactions: int
    revenue_cents: int


class ReportSummaryResponse(BaseModel):
    period_start: datetime
    period_end: datetime
    total_revenue_cents: int
    refunded_cents: int
    net_revenue_cents: int
    total_transactions: int
    success_rate_bps: int
    by_gateway: list[GatewayBreakdownItem]
    by_payment_method: list[PaymentMethodBreakdownItem]


class ReportGenerateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=160)
    report_type: Literal["revenue_summary", "transaction_ledger", "gateway_health"]
    start_date: datetime | None = None
    end_date: datetime | None = None


class ReportRecordResponse(BaseModel):
    id: UUID
    title: str
    report_type: str
    period_start: datetime
    period_end: datetime
    summary_json: dict[str, Any]
    created_at: datetime
