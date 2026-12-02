from uuid import UUID

from app.api.v1.deps import get_current_context
from app.core.security import CurrentContext
from app.db.session import get_db_session
from app.repositories.product_repo import ProductRepository
from app.schemas.common import PaginatedResponse
from app.schemas.products import ProductDetailResponse, ProductListItem
from app.services.workspace_service import ProductService
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

router = APIRouter(prefix="/products", tags=["products"])


def _get_service(session: AsyncSession = Depends(get_db_session)) -> ProductService:
    return ProductService(ProductRepository(session))


@router.get("", response_model=PaginatedResponse[ProductListItem])
async def list_products(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    search: str | None = Query(default=None, max_length=120),
    category: str | None = Query(default=None, max_length=80),
    ctx: CurrentContext = Depends(get_current_context),
    service: ProductService = Depends(_get_service),
) -> PaginatedResponse[ProductListItem]:
    return await service.list_products(
        ctx.organization_id,
        page=page,
        page_size=page_size,
        search=search,
        category=category,
    )


@router.get("/{product_id}", response_model=ProductDetailResponse)
async def get_product_detail(
    product_id: UUID,
    ctx: CurrentContext = Depends(get_current_context),
    service: ProductService = Depends(_get_service),
) -> ProductDetailResponse:
    return await service.get_product(ctx.organization_id, product_id)
