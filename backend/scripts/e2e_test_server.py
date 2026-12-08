"""Deterministic E2E test server (FastAPI + SQLite + local HS256 auth server).

Used exclusively in Mode A (deterministic browser CI) so Next.js SSR middleware,
browser Supabase client, and FastAPI JWT verification run end-to-end without
external secrets, Gemini API keys, or production database credentials.
"""

import asyncio
import json
import os
import sys
from datetime import UTC, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from uuid import UUID, uuid4

import jwt
import uvicorn
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# Configure deterministic test environment BEFORE importing app modules
BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BACKEND_DIR / "e2e_test.db"
if DB_PATH.exists():
    DB_PATH.unlink()

TEST_JWT_SECRET = "e2e-test-secret-minimum-32-characters-long-hs256"  # noqa: S105
AUTH_PORT = int(os.getenv("E2E_AUTH_PORT", "54321"))
API_PORT = int(os.getenv("E2E_API_PORT", "8000"))
FRONTEND_ORIGIN = os.getenv("E2E_FRONTEND_ORIGIN", "http://localhost:3001")
AUTH_BASE_URL = f"http://127.0.0.1:{AUTH_PORT}"

os.environ["ENVIRONMENT"] = "test"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{DB_PATH.as_posix()}"
os.environ["RUNTIME_DATABASE_URL"] = ""
os.environ["SUPABASE_URL"] = AUTH_BASE_URL
os.environ["SUPABASE_JWT_SECRET"] = TEST_JWT_SECRET
os.environ["SUPABASE_JWT_ALLOWED_ALGORITHMS"] = '["HS256"]'
os.environ["CORS_ORIGINS"] = json.dumps(
    [FRONTEND_ORIGIN, "http://127.0.0.1:3001", "http://localhost:3000"]
)
os.environ["GEMINI_API_KEY"] = ""
os.environ["RATE_LIMIT_REQUESTS"] = os.getenv("E2E_RATE_LIMIT_REQUESTS", "5000")
os.environ["SENSITIVE_RATE_LIMIT_REQUESTS"] = os.getenv("E2E_SENSITIVE_RATE_LIMIT_REQUESTS", "2000")

sys.path.insert(0, str(BACKEND_DIR))

from app.api.v1.endpoints.intents import get_intent_provider  # noqa: E402
from app.db.base import Base  # noqa: E402
from app.intelligence.provider import IntentProvider, ProviderCompileResult  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.commerce import (  # noqa: E402
    Customer,
    Product,
    Transaction,
    TransactionEvent,
    TransactionItem,
)
from app.models.organization import Organization, OrganizationMembership, Profile  # noqa: E402
from app.schemas.intent import (  # noqa: E402
    CompiledIntent,
    IntentType,
    OutputFormat,
    RankingMetric,
    RelativeTimePreset,
)

E2E_PASSWORD = os.getenv("E2E_TEST_PASSWORD", "WayfoldE2E!2026")
E2E_USERS = {
    "admin@wayfold.example": {
        "id": UUID("10000000-0000-0000-0000-000000000001"),
        "role": "ADMIN",
        "full_name": "E2E Admin",
    },
    "operator@wayfold.example": {
        "id": UUID("10000000-0000-0000-0000-000000000002"),
        "role": "OPERATOR",
        "full_name": "E2E Operator",
    },
    "analyst@wayfold.example": {
        "id": UUID("10000000-0000-0000-0000-000000000003"),
        "role": "ANALYST",
        "full_name": "E2E Analyst",
    },
    "viewer@wayfold.example": {
        "id": UUID("10000000-0000-0000-0000-000000000004"),
        "role": "VIEWER",
        "full_name": "E2E Viewer",
    },
}


class DeterministicE2EIntentProvider(IntentProvider):
    """Deterministic intent compiler for E2E browser CI without live Gemini."""

    async def compile_intent(self, objective: str) -> ProviderCompileResult:
        lower = objective.lower()
        if "clarify" in lower or lower.strip() == "compare products":
            compiled = CompiledIntent(
                intent_type=IntentType.PRODUCT_RANKING,
                primary_objective=objective,
                time_preset=RelativeTimePreset.LAST_30_DAYS,
                ranking_metric=None,
                ranking_limit=3,
            )
        elif "unsupported" in lower or "weather" in lower:
            compiled = CompiledIntent(
                intent_type=IntentType.UNSUPPORTED,
                primary_objective=objective,
                unsupported_capabilities=["External weather queries are not supported."],
            )
        elif "gateway" in lower:
            compiled = CompiledIntent(
                intent_type=IntentType.GATEWAY_COMPARISON,
                primary_objective=objective,
                time_preset=RelativeTimePreset.THIS_MONTH,
                requested_output=OutputFormat.WORKSPACE_VIEW,
            )
        elif lower.strip() == "generate a report":
            compiled = CompiledIntent(
                intent_type=IntentType.CLARIFICATION_REQUIRED,
                primary_objective=objective,
                requested_capabilities=[IntentType.CLARIFICATION_REQUIRED],
                clarification_field="report_type",
                report_type=None,
                time_preset=None,
                requested_output=OutputFormat.WORKSPACE_VIEW,
            )
        elif "report" in lower:
            compiled = CompiledIntent(
                intent_type=IntentType.REPORT_GENERATION,
                primary_objective=objective,
                time_preset=RelativeTimePreset.PREVIOUS_CALENDAR_MONTH,
                requested_output=OutputFormat.SUMMARY_REPORT,
                report_type="revenue_summary",
            )
        elif (
            ("top" in lower and "product" in lower)
            or "these products" in lower
            or "those products" in lower
        ):
            compiled = CompiledIntent(
                intent_type=IntentType.PRODUCT_COMPARISON,
                primary_objective=objective,
                time_preset=RelativeTimePreset.LAST_30_DAYS,
                ranking_metric=RankingMetric.REVENUE,
                ranking_limit=3,
            )
        elif "highest-value" in lower or ("five" in lower and "failed" in lower):
            compiled = CompiledIntent(
                intent_type=IntentType.TRANSACTION_SEARCH,
                primary_objective=objective,
                time_preset=RelativeTimePreset.LAST_30_DAYS,
                transaction_status="failed",
                ranking_metric=RankingMetric.AMOUNT,
                ranking_limit=5,
            )
        elif "failed" in lower or "investigate" in lower:
            compiled = CompiledIntent(
                intent_type=IntentType.FAILURE_INVESTIGATION,
                primary_objective=objective,
                time_preset=RelativeTimePreset.LAST_7_DAYS,
                include_affected_customers=True,
                include_root_cause_evidence=True,
            )
        elif "trend" in lower:
            compiled = CompiledIntent(
                intent_type=IntentType.REVENUE_TREND,
                primary_objective=objective,
                time_preset=RelativeTimePreset.LAST_30_DAYS,
            )
        else:
            compiled = CompiledIntent(
                intent_type=IntentType.REVENUE_ANALYSIS,
                primary_objective=objective,
                time_preset=RelativeTimePreset.LAST_30_DAYS,
            )
        return ProviderCompileResult(
            intent=compiled, provider_model="deterministic-e2e", latency_ms=5
        )


def _issue_token(email: str, user_id: UUID) -> tuple[str, int]:
    now = datetime.now(UTC)
    exp = int((now + timedelta(hours=2)).timestamp())
    token = jwt.encode(
        {
            "sub": str(user_id),
            "email": email,
            "aud": "authenticated",
            "iss": f"{AUTH_BASE_URL}/auth/v1",
            "iat": int(now.timestamp()),
            "exp": exp,
        },
        TEST_JWT_SECRET,
        algorithm="HS256",
    )
    return token, exp


class _MockAuthHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        return

    def _send_json(self, code: int, payload: dict[str, object]) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self._send_json(200, {})

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length > 0 else b"{}"
        data = json.loads(raw.decode("utf-8") or "{}")

        if self.path.startswith("/auth/v1/token"):
            email = str(data.get("email", "")).lower().strip()
            password = str(data.get("password", ""))
            user = E2E_USERS.get(email)
            if not user or password != E2E_PASSWORD:
                self._send_json(
                    400,
                    {"error": "invalid_grant", "error_description": "Invalid login credentials"},
                )
                return
            uid: UUID = user["id"]  # type: ignore[assignment]
            token, exp = _issue_token(email, uid)
            self._send_json(
                200,
                {
                    "access_token": token,
                    "token_type": "bearer",
                    "expires_in": 7200,
                    "expires_at": exp,
                    "refresh_token": f"refresh-{uid}",
                    "user": {
                        "id": str(uid),
                        "aud": "authenticated",
                        "role": "authenticated",
                        "email": email,
                    },
                },
            )
            return

        if self.path.startswith("/auth/v1/logout"):
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            return

        self._send_json(404, {"error": "not_found"})

    def do_GET(self) -> None:
        if self.path.startswith("/auth/v1/user"):
            auth_hdr = self.headers.get("Authorization", "")
            if not auth_hdr.startswith("Bearer "):
                self._send_json(401, {"error": "unauthorized"})
                return
            token = auth_hdr[7:].strip()
            try:
                decoded = jwt.decode(
                    token,
                    TEST_JWT_SECRET,
                    algorithms=["HS256"],
                    audience="authenticated",
                    issuer=f"{AUTH_BASE_URL}/auth/v1",
                )
                self._send_json(
                    200,
                    {
                        "id": decoded["sub"],
                        "aud": "authenticated",
                        "role": "authenticated",
                        "email": decoded["email"],
                    },
                )
            except Exception:
                self._send_json(401, {"error": "invalid_token"})
            return
        self._send_json(404, {"error": "not_found"})


async def _seed_e2e_db() -> None:
    engine = create_async_engine(os.environ["DATABASE_URL"], echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    now = datetime.now(UTC)
    prev_month_mid = (now.replace(day=1) - timedelta(days=15)).replace(hour=12, minute=0)

    async with factory() as session:
        org = Organization(
            id=UUID("20000000-0000-0000-0000-000000000001"),
            name="Meridian Commerce",
            slug="spectov-ops",
        )
        other_org = Organization(
            id=UUID("20000000-0000-0000-0000-000000000002"),
            name="Isolated Org",
            slug="isolated-org",
        )
        session.add_all([org, other_org])

        for email, info in E2E_USERS.items():
            uid: UUID = info["id"]  # type: ignore[assignment]
            session.add(Profile(id=uid, email=email, full_name=str(info["full_name"])))
            session.add(
                OrganizationMembership(
                    organization_id=org.id,
                    user_id=uid,
                    role=str(info["role"]),
                )
            )

        customers = [
            Customer(
                id=uuid4(),
                organization_id=org.id,
                name=f"E2E Customer {i + 1}",
                email=f"cust{i + 1}@meridian.e2e",
                company=f"Meridian Client {i + 1}",
                segment="enterprise" if i % 2 == 0 else "mid_market",
                country="US",
                status="active",
            )
            for i in range(6)
        ]
        session.add_all(customers)

        products = [
            Product(
                id=uuid4(),
                organization_id=org.id,
                sku=f"SKU-E2E-{i + 1}",
                name=name,
                category="software",
                unit_price_cents=price,
                currency="USD",
                is_active=True,
            )
            for i, (name, price) in enumerate(
                [
                    ("Wayfold Enterprise Suite", 120_000),
                    ("PayPulse Telemetry Pro", 65_000),
                    ("Checkout Guardrail SDK", 30_000),
                    ("Analytics Connector", 15_000),
                ]
            )
        ]
        session.add_all(products)

        # Succeeded transactions (current + previous calendar month)
        for i in range(4):
            prod = products[i]
            qty = 4 - i
            amt = prod.unit_price_cents * qty
            tx = Transaction(
                id=uuid4(),
                organization_id=org.id,
                customer_id=customers[i % len(customers)].id,
                reference=f"TX-E2E-SUCC-{i + 1}",
                status="succeeded",
                amount_cents=amt,
                currency="USD",
                payment_method="card",
                payment_gateway="StripeCore" if i % 2 == 0 else "AdyenDirect",
                occurred_at=now - timedelta(days=i + 1),
            )
            session.add(tx)
            session.add(
                TransactionItem(
                    organization_id=org.id,
                    transaction_id=tx.id,
                    product_id=prod.id,
                    quantity=qty,
                    unit_price_cents=prod.unit_price_cents,
                    total_cents=amt,
                )
            )

        # Previous calendar month succeeded transactions for Scenario C report
        for i in range(3):
            tx_pm = Transaction(
                id=uuid4(),
                organization_id=org.id,
                customer_id=customers[i].id,
                reference=f"TX-E2E-PM-{i + 1}",
                status="succeeded",
                amount_cents=50_000 + i * 10_000,
                currency="USD",
                payment_method="card",
                payment_gateway="StripeCore",
                occurred_at=prev_month_mid - timedelta(days=i),
            )
            session.add(tx_pm)

        # Seeded PayPulse Gateway failure incident (8 failed tx + timeout events)
        for i in range(8):
            ftx = Transaction(
                id=uuid4(),
                organization_id=org.id,
                customer_id=customers[i % len(customers)].id,
                reference=f"TX-E2E-FAIL-{i + 1}",
                status="failed",
                amount_cents=40_000 + i * 12_500,
                currency="USD",
                payment_method="card",
                payment_gateway="PayPulse Gateway",
                failure_code="GATEWAY_TIMEOUT",
                failure_reason="Upstream settlement timeout after 15000ms on PayPulse Gateway.",
                occurred_at=now - timedelta(days=1, hours=i),
            )
            session.add(ftx)
            session.add(
                TransactionEvent(
                    organization_id=org.id,
                    transaction_id=ftx.id,
                    event_type="gateway_timeout",
                    status="504",
                    gateway="PayPulse Gateway",
                    latency_ms=15000,
                    message="PayPulse Gateway upstream socket timeout",
                    occurred_at=now - timedelta(days=1, hours=i),
                )
            )

        await session.commit()
    await engine.dispose()


def main() -> None:
    asyncio.run(_seed_e2e_db())

    auth_server = ThreadingHTTPServer(("127.0.0.1", AUTH_PORT), _MockAuthHandler)
    auth_thread = ThreadingHTTPServer
    _ = auth_thread
    t = Thread(target=auth_server.serve_forever, daemon=True)
    t.start()

    app = create_app()
    provider = DeterministicE2EIntentProvider()
    app.dependency_overrides[get_intent_provider] = lambda: provider
    uvicorn.run(app, host="127.0.0.1", port=API_PORT, log_level="warning")


if __name__ == "__main__":
    main()
