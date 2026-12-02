from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from app.core.security import CurrentContext
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession


@dataclass(frozen=True, slots=True)
class ActionExecutionContext:
    """Isolated execution context passed to a single action handler invocation."""

    user_ctx: CurrentContext
    workflow_id: UUID
    step_key: str
    session: AsyncSession
    parameters: Mapping[str, Any]
    upstream_artifacts: Mapping[str, BaseModel]
    correlation_id: str | None = None
    objective: str = ""
    intent_type: str = ""
    time_label: str = ""


def parse_iso_datetime(value: Any, *, default: datetime | None = None) -> datetime:
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=UTC)
    if isinstance(value, str) and value.strip():
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    if default is not None:
        return default
    raise ValueError(f"Invalid datetime parameter: {value!r}")
