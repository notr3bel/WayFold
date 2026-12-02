from app.core.config import Settings, get_settings
from app.db.session import get_db_session
from app.schemas.common import HealthResponse
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check(
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    db_status = "ok"
    try:
        await session.execute(text("SELECT 1"))
    except Exception:
        db_status = "unavailable"

    overall = "ok" if db_status == "ok" else "degraded"
    return HealthResponse(
        status=overall,
        environment=settings.ENVIRONMENT,
        database=db_status,
    )
