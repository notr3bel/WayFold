from uuid import UUID

from app.core.security import OrgRole
from pydantic import BaseModel


class OrganizationInfo(BaseModel):
    id: UUID
    name: str
    slug: str


class UserContextResponse(BaseModel):
    user_id: UUID
    email: str
    full_name: str | None
    role: OrgRole
    organization: OrganizationInfo
