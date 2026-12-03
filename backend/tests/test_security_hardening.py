import logging
import time
from datetime import UTC, datetime, timedelta
from unittest.mock import patch
from uuid import uuid4

import jwt
import pytest
from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.logging import _redact_sensitive_data
from app.core.rate_limit import InMemoryRateLimiter
from app.core.security import sanitize_csv_cell, verify_supabase_jwt
from httpx import AsyncClient
from tests.conftest import TEST_ISSUER, TEST_JWT_SECRET, make_jwt


def test_jwt_rejects_disallowed_algorithm_and_none() -> None:
    cfg = Settings(
        ENVIRONMENT="test",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        SUPABASE_JWT_ALLOWED_ALGORITHMS=["ES256", "RS256"],
    )
    # HS256 token must be rejected when only ES256/RS256 are allowlisted
    hs256_token = make_jwt(uuid4())
    with pytest.raises(AuthenticationError, match="disallowed"):
        verify_supabase_jwt(hs256_token, settings=cfg)

    # Unsigned 'none' algorithm token must always be rejected
    none_token = jwt.encode(
        {
            "sub": str(uuid4()),
            "aud": "authenticated",
            "iss": TEST_ISSUER,
            "exp": int((datetime.now(UTC) + timedelta(minutes=10)).timestamp()),
        },
        "",
        algorithm="none",
    )
    with pytest.raises(AuthenticationError):
        verify_supabase_jwt(none_token, settings=cfg)


def test_jwt_rejects_invalid_signature_and_wrong_audience() -> None:
    cfg = Settings(
        ENVIRONMENT="test",
        DATABASE_URL="sqlite+aiosqlite:///:memory:",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_JWT_SECRET=TEST_JWT_SECRET,
        SUPABASE_JWT_ALLOWED_ALGORITHMS=["HS256"],
    )
    bad_sig = make_jwt(uuid4(), secret="wrong-secret-key-at-least-32-characters-long")
    with pytest.raises(AuthenticationError, match="Invalid access token"):
        verify_supabase_jwt(bad_sig, settings=cfg)

    bad_aud = make_jwt(uuid4(), audience="anon")
    with pytest.raises(AuthenticationError, match="audience"):
        verify_supabase_jwt(bad_aud, settings=cfg)


def test_rate_limiter_enforces_limit_and_bounds_clients() -> None:
    limiter = InMemoryRateLimiter(
        max_requests=2,
        window_seconds=60,
        max_clients=3,
        cleanup_interval_seconds=60,
    )
    assert limiter.is_allowed("10.0.0.1")[0] is True
    assert limiter.is_allowed("10.0.0.1")[0] is True
    allowed, retry_after = limiter.is_allowed("10.0.0.1")
    assert allowed is False
    assert retry_after >= 1

    # Adding more than max_clients triggers bounded LRU eviction
    limiter.is_allowed("10.0.0.2")
    limiter.is_allowed("10.0.0.3")
    limiter.is_allowed("10.0.0.4")
    assert limiter.tracked_clients() <= 3


def test_rate_limiter_prunes_expired_clients() -> None:
    base_time = 1000.0
    with patch("app.core.rate_limit.time.monotonic", return_value=base_time):
        limiter = InMemoryRateLimiter(
            max_requests=5,
            window_seconds=1,
            max_clients=100,
            cleanup_interval_seconds=0,
        )
        limiter.is_allowed("stale-client")
        assert limiter.tracked_clients() == 1

    # Advance past window_seconds; stale client should be pruned
    with patch("app.core.rate_limit.time.monotonic", return_value=base_time + 5.0):
        limiter.is_allowed("fresh-client")
        assert limiter.tracked_clients() == 1


@pytest.mark.asyncio
async def test_api_rate_limit_429_and_retry_after(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    token = make_jwt(seeded_context["admin_id"])  # type: ignore[arg-type]
    headers = {"Authorization": f"Bearer {token}"}

    # Default sensitive limit is 30/min; exhaust it to verify 429 + Retry-After
    last_resp = None
    for _ in range(35):
        last_resp = await client.get("/api/v1/auth/me", headers=headers)
        if last_resp.status_code == 429:
            break

    assert last_resp is not None
    assert last_resp.status_code == 429
    assert "Retry-After" in last_resp.headers
    assert last_resp.json()["error"]["code"] == "rate_limit_exceeded"


@pytest.mark.asyncio
async def test_excessive_date_range_rejected(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    token = make_jwt(seeded_context["admin_id"])  # type: ignore[arg-type]
    headers = {"Authorization": f"Bearer {token}"}
    now = datetime.now(UTC)

    resp = await client.get(
        "/api/v1/dashboard/summary",
        params={
            "start_date": (now - timedelta(days=400)).isoformat(),
            "end_date": now.isoformat(),
        },
        headers=headers,
    )
    assert resp.status_code == 400
    assert "365" in resp.json()["error"]["message"]


def test_csv_formula_injection_all_prefixes() -> None:
    for prefix in ("=", "+", "-", "@", "\t", "\r"):
        raw = f"{prefix}SUM(A1:A2)"
        assert sanitize_csv_cell(raw) == f"'{raw}"
    assert sanitize_csv_cell("Normal Corp") == "Normal Corp"


def test_sensitive_log_redaction() -> None:
    dummy_logger = logging.getLogger("test")
    event = {
        "event": "test_event",
        "authorization": "Bearer secret-jwt",
        "supabase_jwt_secret": "super-secret",
        "access_token": "tok_123",
        "safe_field": "ok",
    }
    redacted = _redact_sensitive_data(dummy_logger, "info", event)
    assert redacted["authorization"] == "[REDACTED]"
    assert redacted["supabase_jwt_secret"] == "[REDACTED]"
    assert redacted["access_token"] == "[REDACTED]"
    assert redacted["safe_field"] == "ok"
    assert time.monotonic() > 0


def test_production_requires_runtime_database_url() -> None:
    from pydantic import ValidationError

    with pytest.raises(ValidationError, match="RUNTIME_DATABASE_URL"):
        Settings(
            ENVIRONMENT="production",
            DATABASE_URL="postgresql+asyncpg://postgres:pw@db.example.supabase.co:5432/postgres",
            RUNTIME_DATABASE_URL=None,
            SUPABASE_URL="https://example.supabase.co",
        )

    with pytest.raises(ValidationError, match="privileged role"):
        Settings(
            ENVIRONMENT="production",
            DATABASE_URL=None,
            RUNTIME_DATABASE_URL="postgresql+asyncpg://postgres.proj:pw@aws-0.pooler.supabase.com:5432/postgres",
            SUPABASE_URL="https://example.supabase.co",
        )

    cfg = Settings(
        _env_file=None,
        ENVIRONMENT="production",
        DATABASE_URL=None,
        RUNTIME_DATABASE_URL="postgresql+asyncpg://wayfold_runtime:pw@aws-0.pooler.supabase.com:5432/postgres",
        SUPABASE_URL="https://example.supabase.co",
    )
    assert cfg.runtime_database_url.startswith("postgresql+asyncpg://wayfold_runtime:")
    assert cfg.use_pgbouncer_compat is True
