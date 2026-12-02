"""Live PostgreSQL & Supabase administrative integration smoke test.

Uses DATABASE_URL (administrative/migration connection) to verify schema,
Alembic revision, seeded row counts, monetary invariants, RLS policies,
and organization memberships.

Usage:
    python -m scripts.pg_smoke_test
"""

import asyncio
import sys

from app.core.config import get_settings
from app.models.commerce import (
    Customer,
    Product,
    Transaction,
    TransactionEvent,
    TransactionItem,
)
from app.models.organization import Organization, OrganizationMembership, Profile
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

EXPECTED_TABLES = {
    "organizations",
    "profiles",
    "organization_memberships",
    "customers",
    "products",
    "transactions",
    "transaction_items",
    "transaction_events",
    "reports",
    "workflow_runs",
    "workflow_steps",
    "audit_logs",
}


async def run_pg_smoke_test() -> int:
    settings = get_settings()
    if not settings.DATABASE_URL or settings.DATABASE_URL.startswith("sqlite"):
        print("ERROR: Administrative PostgreSQL DATABASE_URL is required.", file=sys.stderr)
        return 1

    connect_args: dict[str, object] = {"timeout": 10}
    if "@localhost" not in settings.DATABASE_URL and "@127.0.0.1" not in settings.DATABASE_URL:
        connect_args["ssl"] = "require"
    if ":6543/" in settings.DATABASE_URL or "pooler.supabase.com" in settings.DATABASE_URL:
        connect_args["statement_cache_size"] = 0

    engine = create_async_engine(settings.DATABASE_URL, connect_args=connect_args)
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    try:
        async with factory() as session:
            # 1. Basic connectivity & Alembic revision
            version = (await session.execute(text("SELECT version()"))).scalar_one()
            alembic_rev = (
                await session.execute(
                    text("SELECT version_num FROM public.alembic_version LIMIT 1")
                )
            ).scalar_one_or_none()
            print(f"[OK] Connected to PostgreSQL: {version}")
            print(f"[OK] Alembic revision: {alembic_rev}")

            # 2. Verify all 12 application tables exist
            present_tables = set(
                (
                    await session.execute(
                        text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
                    )
                )
                .scalars()
                .all()
            )
            missing_tables = EXPECTED_TABLES - present_tables
            if missing_tables:
                print(f"FAIL: Missing tables: {sorted(missing_tables)}")
                return 1
            print(f"[OK] All {len(EXPECTED_TABLES)} application tables present")

            # 3. Verify seeded organization & row counts
            org = (
                await session.execute(
                    select(Organization).where(Organization.slug == "spectov-ops")
                )
            ).scalar_one_or_none()
            if org is None:
                print("FAIL: Seeded organization 'spectov-ops' not found.")
                return 1

            cust_count = int(
                (
                    await session.execute(
                        select(func.count(Customer.id)).where(Customer.organization_id == org.id)
                    )
                ).scalar_one()
            )
            prod_count = int(
                (
                    await session.execute(
                        select(func.count(Product.id)).where(Product.organization_id == org.id)
                    )
                ).scalar_one()
            )
            tx_count = int(
                (
                    await session.execute(
                        select(func.count(Transaction.id)).where(
                            Transaction.organization_id == org.id
                        )
                    )
                ).scalar_one()
            )
            item_count = int(
                (
                    await session.execute(
                        select(func.count(TransactionItem.id)).where(
                            TransactionItem.organization_id == org.id
                        )
                    )
                ).scalar_one()
            )
            event_count = int(
                (
                    await session.execute(
                        select(func.count(TransactionEvent.id)).where(
                            TransactionEvent.organization_id == org.id
                        )
                    )
                ).scalar_one()
            )
            print(
                f"[OK] Org '{org.name}' ({org.slug}): customers={cust_count}, "
                f"products={prod_count}, transactions={tx_count}, "
                f"items={item_count}, events={event_count}"
            )

            # 4. Monetary invariant & referential integrity
            mismatch = (
                await session.execute(
                    select(Transaction.id)
                    .join(
                        TransactionItem,
                        (TransactionItem.transaction_id == Transaction.id)
                        & (TransactionItem.organization_id == Transaction.organization_id),
                    )
                    .where(Transaction.organization_id == org.id)
                    .group_by(Transaction.id, Transaction.amount_cents)
                    .having(Transaction.amount_cents != func.sum(TransactionItem.total_cents))
                    .limit(1)
                )
            ).first()
            if mismatch is not None:
                print(f"FAIL: Monetary mismatch on transaction {mismatch[0]}")
                return 1
            print(
                "[OK] Monetary invariant verified: transaction.amount_cents == sum(items.total_cents)"
            )

            # 5. PayPulse Gateway timeout incident
            incident_stats = (
                await session.execute(
                    select(
                        func.count(Transaction.id),
                        func.min(Transaction.occurred_at),
                        func.max(Transaction.occurred_at),
                    ).where(
                        Transaction.organization_id == org.id,
                        Transaction.payment_gateway == "PayPulse Gateway",
                        Transaction.failure_code == "GATEWAY_TIMEOUT",
                    )
                )
            ).one()
            if int(incident_stats[0] or 0) == 0:
                print("FAIL: Expected PayPulse Gateway GATEWAY_TIMEOUT incident rows not found.")
                return 1
            print(
                f"[OK] PayPulse Gateway timeout incident: {incident_stats[0]} rows "
                f"({incident_stats[1].isoformat()} .. {incident_stats[2].isoformat()})"
            )

            # 6. RLS enablement, policies, and grants (catalog check)
            rls_disabled = (
                (
                    await session.execute(
                        text(
                            """
                        SELECT relname FROM pg_class
                        WHERE relnamespace = 'public'::regnamespace
                          AND relkind = 'r'
                          AND relname = ANY(:tables)
                          AND NOT relrowsecurity
                        """
                        ),
                        {"tables": list(EXPECTED_TABLES | {"alembic_version"})},
                    )
                )
                .scalars()
                .all()
            )
            if rls_disabled:
                print(f"FAIL: RLS not enabled on: {rls_disabled}")
                return 1

            policy_count = int(
                (
                    await session.execute(
                        text("SELECT count(*) FROM pg_policies WHERE schemaname = 'public'")
                    )
                ).scalar_one()
            )
            anon_privs = int(
                (
                    await session.execute(
                        text(
                            "SELECT count(*) FROM information_schema.table_privileges "
                            "WHERE grantee = 'anon' AND table_schema = 'public'"
                        )
                    )
                ).scalar_one()
            )
            if policy_count < 13 or anon_privs > 0:
                print(f"FAIL: policy_count={policy_count}, anon_privs={anon_privs}")
                return 1
            print(
                f"[OK] RLS enabled on all tables + alembic_version; "
                f"{policy_count} policies; anon privs=0"
            )

            # 7. Organization memberships
            members = (
                await session.execute(
                    select(Profile.email, OrganizationMembership.role)
                    .join(OrganizationMembership, OrganizationMembership.user_id == Profile.id)
                    .where(OrganizationMembership.organization_id == org.id)
                    .order_by(Profile.email)
                )
            ).all()
            print(
                f"[INFO] Provisioned org memberships ({len(members)}): "
                f"{[(e, r) for e, r in members]}"
            )

        return 0
    finally:
        await engine.dispose()


def main() -> None:
    raise SystemExit(asyncio.run(run_pg_smoke_test()))


if __name__ == "__main__":
    main()
