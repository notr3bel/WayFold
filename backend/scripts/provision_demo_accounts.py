"""Idempotent demonstration profile & organization membership provisioning script.

This script NEVER invents user UUIDs and NEVER inserts passwords into auth.users.
Users must already exist in Supabase Authentication (auth.users).

Usage:
    python -m scripts.provision_demo_accounts
"""

import asyncio
import sys

from app.core.config import get_settings
from app.db.session import get_engine, get_session_factory
from app.models.organization import Organization, OrganizationMembership, Profile
from sqlalchemy import select, text

DEMO_ACCOUNTS: list[tuple[str, str, str]] = [
    ("admin@wayfold.example", "Meridian Admin", "ADMIN"),
    ("operator@wayfold.example", "Meridian Operator", "OPERATOR"),
    ("analyst@wayfold.example", "Meridian Analyst", "ANALYST"),
    ("viewer@wayfold.example", "Meridian Viewer", "VIEWER"),
]


async def provision_demo_accounts() -> int:
    settings = get_settings()
    if settings.DATABASE_URL.startswith("sqlite"):
        print("ERROR: PostgreSQL/Supabase DATABASE_URL is required.", file=sys.stderr)
        return 1

    factory = get_session_factory()
    async with factory() as session:
        org = (
            await session.execute(select(Organization).where(Organization.slug == "spectov-ops"))
        ).scalar_one_or_none()
        if org is None:
            print(
                "ERROR: Organization 'spectov-ops' not found. Run `python -m scripts.seed` first."
            )
            return 1

        missing: list[str] = []
        provisioned = 0

        for email, full_name, role in DEMO_ACCOUNTS:
            auth_row = (
                await session.execute(
                    text("SELECT id FROM auth.users WHERE lower(email) = lower(:email) LIMIT 1"),
                    {"email": email},
                )
            ).first()

            if auth_row is None:
                missing.append(email)
                continue

            user_id = auth_row[0]

            profile = (
                await session.execute(select(Profile).where(Profile.id == user_id))
            ).scalar_one_or_none()
            if profile is None:
                profile = Profile(id=user_id, email=email, full_name=full_name)
                session.add(profile)
                await session.flush()
            else:
                profile.email = email
                profile.full_name = full_name

            membership = (
                await session.execute(
                    select(OrganizationMembership).where(
                        OrganizationMembership.organization_id == org.id,
                        OrganizationMembership.user_id == user_id,
                    )
                )
            ).scalar_one_or_none()
            if membership is None:
                membership = OrganizationMembership(
                    organization_id=org.id,
                    user_id=user_id,
                    role=role,
                )
                session.add(membership)
            else:
                membership.role = role

            provisioned += 1
            print(f"[OK] Provisioned {email} -> {org.name} ({role})")

        await session.commit()

        if missing:
            print(
                f"PENDING: {len(missing)} Supabase Auth user(s) not yet created in auth.users: "
                + ", ".join(missing)
            )
            return 2

        print(f"[OK] All {provisioned} demonstration accounts provisioned.")
        return 0


def main() -> None:
    async def _run() -> int:
        try:
            return await provision_demo_accounts()
        finally:
            await get_engine().dispose()

    raise SystemExit(asyncio.run(_run()))


if __name__ == "__main__":
    main()
