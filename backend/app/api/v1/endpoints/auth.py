from app.api.v1.deps import get_current_context
from app.core.security import CurrentContext
from app.schemas.auth import OrganizationInfo, UserContextResponse
from fastapi import APIRouter, Depends

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=UserContextResponse)
async def read_current_user(
    ctx: CurrentContext = Depends(get_current_context),
) -> UserContextResponse:
    return UserContextResponse(
        user_id=ctx.user_id,
        email=ctx.email,
        full_name=ctx.full_name,
        role=ctx.role,
        organization=OrganizationInfo(
            id=ctx.organization_id,
            name=ctx.organization_name,
            slug=ctx.organization_slug,
        ),
    )
