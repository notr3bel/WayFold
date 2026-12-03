from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field

AuditOutcome = Literal["success", "failure", "warning", "info"]


class AuditLogItem(BaseModel):
    id: UUID
    organization_id: UUID
    actor_user_id: UUID | None = None
    actor_email: str | None = None
    action: str
    resource_type: str
    resource_id: str | None = None
    correlation_id: str | None = None
    outcome: AuditOutcome
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class AuditLogSummary(BaseModel):
    total_events: int
    success_count: int
    failure_count: int
    recovery_count: int


class AuditLogListResponse(BaseModel):
    items: list[AuditLogItem]
    total: int
    page: int
    page_size: int
    summary: AuditLogSummary
