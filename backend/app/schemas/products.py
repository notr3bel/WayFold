from datetime import datetime
from uuid import UUID

from pydantic import BaseModel


class ProductListItem(BaseModel):
    id: UUID
    sku: str
    name: str
    category: str
    unit_price_cents: int
    currency: str
    is_active: bool
    units_sold: int
    revenue_cents: int
    created_at: datetime


class ProductPerformance(BaseModel):
    total_orders: int
    units_sold: int
    revenue_cents: int
    refunded_units: int
    currency: str = "USD"


class ProductDetailResponse(BaseModel):
    id: UUID
    sku: str
    name: str
    category: str
    description: str | None
    unit_price_cents: int
    currency: str
    is_active: bool
    created_at: datetime
    performance: ProductPerformance
