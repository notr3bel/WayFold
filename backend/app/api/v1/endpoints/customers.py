from typing import Literal
from uuid import UUID

from app.api.v1.deps import get_current_context
from app.core.security import CurrentContext
from app.db.session import get_db_session
from app.repositories.customer_repo import CustomerRepository
from app.schemas.common import PaginatedResponse
from app.schemas.customers import CustomerDetailResponse, CustomerListItem
from app.services.workspace_service import CustomerService
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/customers", tags=["customers"])


def _get_service(session: AsyncSession = Depends(get_db_session)) -> CustomerService:
    return CustomerService(CustomerRepository(session))


@router.get("", response_model=PaginatedResponse[CustomerListItem])
async def list_customers(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    status: Literal["active", "inactive", "flagged"] | None = Query(default=None),
    ctx: CurrentContext = Depends(get_current_context),
    service: CustomerService = Depends(_get_service),
) -> PaginatedResponse[CustomerListItem]:
    return await service.list_customers(
        ctx.organization_id,
        page=page,
        page_size=page_size,
        search=search,
        status=status,
    )


@router.get("/{customer_id}", response_model=CustomerDetailResponse)
async def get_customer_detail(
    customer_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    service: CustomerService = Depends(_get_service),
) -> CustomerDetailResponse:
    return await service.get_customer(ctx.organization_id, customer_id)
