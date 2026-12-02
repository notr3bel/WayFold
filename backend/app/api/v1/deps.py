from collections.abc import Callable
from uuid import UUID

from app.core.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, AuthorizationError
from app.core.security import CurrentContext, OrgRole, verify_supabase_jwt
from app.db.session import get_db_session, set_rls_tenant_context, set_rls_user_context
from app.repositories.auth_repo import AuthRepository
from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    session: AsyncSession = Depends(get_db_session),
    settings: Settings = Depends(get_settings),
) -> CurrentContext:
    """Authenticate Bearer JWT and resolve authoritative organization membership from DB."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Missing or invalid Authorization header")

    principal = verify_supabase_jwt(credentials.credentials, settings=settings)

    requested_org_id: UUID | None = None
    if x_organization_id:
        try:
            requested_org_id = UUID(x_organization_id)
        except ValueError as exc:
            raise AuthorizationError("Invalid X-Organization-Id header") from exc

    await set_rls_user_context(session, principal.user_id)
    repo = AuthRepository(session)
    resolved = await repo.get_user_membership_context(
        user_id=principal.user_id,
        organization_id=requested_org_id,
    )
    if resolved is None:
        raise AuthorizationError("User does not belong to an active organization")

    profile, membership, org = resolved
    await set_rls_tenant_context(session, profile.id, org.id)
    return CurrentContext(
        user_id=profile.id,
        email=profile.email,
        full_name=profile.full_name,
        organization_id=org.id,
        organization_name=org.name,
        organization_slug=org.slug,
        role=OrgRole(membership.role),
    )


def require_roles(*allowed_roles: OrgRole) -> Callable[..., CurrentContext]:
    """Dependency enforcing that the authenticated user holds one of the allowed org roles."""
    allowed = frozenset(allowed_roles)

    async def _role_guard(
        ctx: CurrentContext = Depends(get_current_context),
    ) -> CurrentContext:
        if ctx.role not in allowed:
            raise AuthorizationError(
                f"Role '{ctx.role.value}' is not permitted to perform this action"
            )
        return ctx

    return _role_guard
