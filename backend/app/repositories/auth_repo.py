from uuid import UUID

from app.models.organization import Organization, OrganizationMembership, Profile
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession


class AuthRepository:
    """Data access for user profiles and organization memberships."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_user_membership_context(
        self, user_id: UUID, organization_id: UUID | None = None
    ) -> tuple[Profile, OrganizationMembership, Organization] | None:
        stmt = (
            select(Profile, OrganizationMembership, Organization)
            .join(OrganizationMembership, OrganizationMembership.user_id == Profile.id)
            .join(Organization, Organization.id == OrganizationMembership.organization_id)
            .where(Profile.id == user_id)
        )
        if organization_id is not None:
            stmt = stmt.where(OrganizationMembership.organization_id == organization_id)
        stmt = stmt.order_by(OrganizationMembership.created_at.asc()).limit(1)

        result = await self.session.execute(stmt)
        row = result.first()
        if row is None:
            return None
        return row[0], row[1], row[2]
