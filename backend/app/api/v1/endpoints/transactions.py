from datetime import datetime
from typing import Literal
from uuid import UUID

from app.api.v1.deps import get_current_context
from app.core.security import CurrentContext
from app.db.session import get_db_session
from app.repositories.transaction_repo import TransactionRepository
from app.schemas.common import PaginatedResponse
from app.schemas.transactions import TransactionDetailResponse, TransactionListItem
from app.services.workspace_service import TransactionService
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/transactions", tags=["transactions"])


def _get_service(session: AsyncSession = Depends(get_db_session)) -> TransactionService:
    return TransactionService(TransactionRepository(session))


@router.get("", response_model=PaginatedResponse[TransactionListItem])
async def list_transactions(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    status: Literal["succeeded", "failed", "pending", "refunded"] | None = Query(default=None),
    payment_method: str | None = Query(default=None, max_length=40),
    payment_gateway: str | None = Query(default=None, max_length=64),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    sort_by: Literal[
        "occurred_at", "amount_cents", "status", "reference", "payment_gateway"
    ] = Query(default="occurred_at"),
    sort_order: Literal["asc", "desc"] = Query(default="desc"),
    ctx: CurrentContext = Depends(get_current_context),
    service: TransactionService = Depends(_get_service),
) -> PaginatedResponse[TransactionListItem]:
    return await service.list_transactions(
        ctx.organization_id,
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


@router.get("/{transaction_id}", response_model=TransactionDetailResponse)
async def get_transaction_detail(
    transaction_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    service: TransactionService = Depends(_get_service),
) -> TransactionDetailResponse:
    return await service.get_transaction(ctx.organization_id, transaction_id)
