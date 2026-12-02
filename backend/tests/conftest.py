import os
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Set test environment before importing app modules
os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = "sqlite+aiosqlite:///:memory:"
os.environ["SUPABASE_URL"] = "https://example.supabase.co"
os.environ["SUPABASE_JWT_SECRET"] = "test-secret-minimum-32-characters-long-for-hs256"
os.environ["SUPABASE_JWT_ALLOWED_ALGORITHMS"] = '["HS256"]'
os.environ["CORS_ORIGINS"] = '["http://localhost:3000"]'
if os.getenv("RUN_LIVE_GEMINI_TESTS") != "1":
    os.environ["GEMINI_API_KEY"] = ""

from app.core.config import get_settings
from app.db.base import Base
from app.db.session import get_db_session
from app.main import create_app
from app.models.commerce import (
    Customer,
    Product,
    Transaction,
    TransactionEvent,
    TransactionItem,
)
from app.models.organization import Organization, OrganizationMembership, Profile

TEST_JWT_SECRET = os.environ["SUPABASE_JWT_SECRET"]
TEST_ISSUER = "https://example.supabase.co/auth/v1"


def make_jwt(
    user_id: UUID,
    *,
    email: str = "user@example.com",
    expired: bool = False,
    audience: str = "authenticated",
    issuer: str = TEST_ISSUER,
    secret: str = TEST_JWT_SECRET,
) -> str:
    now = datetime.now(UTC)
    exp = now - timedelta(minutes=5) if expired else now + timedelta(minutes=30)
    payload = {
        "sub": str(user_id),
        "email": email,
        "aud": audience,
        "iss": issuer,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(
        bind=engine, class_=AsyncSession, expire_on_commit=False, autoflush=False
    )
    async with factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def seeded_context(db_session: AsyncSession) -> dict[str, object]:
    now = datetime.now(UTC)
    org_a = Organization(id=uuid4(), name="Org Alpha", slug="org-alpha", plan="enterprise")
    org_b = Organization(id=uuid4(), name="Org Beta", slug="org-beta", plan="enterprise")

    admin_id = uuid4()
    viewer_id = uuid4()
    other_org_user_id = uuid4()

    profiles = [
        Profile(id=admin_id, email="admin@alpha.test", full_name="Alice Admin"),
        Profile(id=viewer_id, email="viewer@alpha.test", full_name="Victor Viewer"),
        Profile(id=other_org_user_id, email="ops@beta.test", full_name="Bob Beta"),
    ]
    memberships = [
        OrganizationMembership(organization_id=org_a.id, user_id=admin_id, role="ADMIN"),
        OrganizationMembership(organization_id=org_a.id, user_id=viewer_id, role="VIEWER"),
        OrganizationMembership(organization_id=org_b.id, user_id=other_org_user_id, role="ADMIN"),
    ]

    # Org A data (includes a formula-injection test name for CSV export testing)
    cust_a1 = Customer(
        id=uuid4(),
        organization_id=org_a.id,
        name="=cmd|' /C calc'!A0",
        email="cust1@alpha.test",
        company="Alpha Co",
        segment="enterprise",
        country="US",
        status="active",
    )
    cust_a2 = Customer(
        id=uuid4(),
        organization_id=org_a.id,
        name="Clara Client",
        email="clara@alpha.test",
        company="Clara Labs",
        segment="mid-market",
        country="GB",
        status="active",
    )
    prod_a1 = Product(
        id=uuid4(),
        organization_id=org_a.id,
        sku="WF-COM-001",
        name="Compute Node",
        category="Compute & Cloud",
        unit_price_cents=10000,
        currency="USD",
        is_active=True,
    )

    tx_a1 = Transaction(
        id=uuid4(),
        organization_id=org_a.id,
        customer_id=cust_a1.id,
        reference="TXN-ALPHA-001",
        status="succeeded",
        amount_cents=20000,
        currency="USD",
        payment_method="corporate_card",
        payment_gateway="StripeCore",
        occurred_at=now - timedelta(hours=3),
    )
    tx_a2 = Transaction(
        id=uuid4(),
        organization_id=org_a.id,
        customer_id=cust_a2.id,
        reference="TXN-ALPHA-002",
        status="failed",
        amount_cents=10000,
        currency="USD",
        payment_method="ach_transfer",
        payment_gateway="PayPulse Gateway",
        failure_code="GATEWAY_TIMEOUT",
        failure_reason="Upstream settlement timeout after 15000ms",
        occurred_at=now - timedelta(hours=1),
    )

    item_a1 = TransactionItem(
        id=uuid4(),
        organization_id=org_a.id,
        transaction_id=tx_a1.id,
        product_id=prod_a1.id,
        quantity=2,
        unit_price_cents=10000,
        total_cents=20000,
    )
    event_a2 = TransactionEvent(
        id=uuid4(),
        organization_id=org_a.id,
        transaction_id=tx_a2.id,
        event_type="gateway_timeout",
        status="failed",
        gateway="PayPulse Gateway",
        latency_ms=15000,
        message="Upstream settlement timeout after 15000ms",
        occurred_at=now - timedelta(hours=1),
    )

    # Org B data (must never leak to Org A)
    cust_b1 = Customer(
        id=uuid4(),
        organization_id=org_b.id,
        name="Beta Secret Customer",
        email="secret@beta.test",
        company="Beta Inc",
        segment="enterprise",
        country="US",
        status="active",
    )
    prod_b1 = Product(
        id=uuid4(),
        organization_id=org_b.id,
        sku="WF-BETA-999",
        name="Beta Secret Product",
        category="Security & Compliance",
        unit_price_cents=50000,
        currency="USD",
        is_active=True,
    )
    tx_b1 = Transaction(
        id=uuid4(),
        organization_id=org_b.id,
        customer_id=cust_b1.id,
        reference="TXN-BETA-999",
        status="succeeded",
        amount_cents=50000,
        currency="USD",
        payment_method="wire_transfer",
        payment_gateway="AdyenDirect",
        occurred_at=now - timedelta(hours=2),
    )

    db_session.add_all(
        [
            org_a,
            org_b,
            *profiles,
            *memberships,
            cust_a1,
            cust_a2,
            prod_a1,
            tx_a1,
            tx_a2,
            item_a1,
            event_a2,
            cust_b1,
            prod_b1,
            tx_b1,
        ]
    )
    await db_session.commit()

    return {
        "org_a": org_a,
        "org_b": org_b,
        "admin_id": admin_id,
        "viewer_id": viewer_id,
        "other_org_user_id": other_org_user_id,
        "tx_a1": tx_a1,
        "tx_a2": tx_a2,
        "tx_b1": tx_b1,
        "cust_a1": cust_a1,
        "cust_b1": cust_b1,
        "prod_a1": prod_a1,
        "prod_b1": prod_b1,
    }


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    get_settings.cache_clear()
    app = create_app(get_settings())

    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db_session] = _override_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as ac:
        yield ac
