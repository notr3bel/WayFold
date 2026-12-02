from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from httpx import AsyncClient
from tests.conftest import make_jwt


@pytest.mark.asyncio
async def test_health_endpoint(client: AsyncClient) -> None:
    resp = await client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert "X-Correlation-ID" in resp.headers
    assert resp.headers["X-Content-Type-Options"] == "nosniff"
    assert resp.headers["X-Frame-Options"] == "DENY"


@pytest.mark.asyncio
async def test_auth_missing_and_invalid_tokens(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    # Missing token
    resp = await client.get("/api/v1/auth/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "authentication_error"

    # Malformed token
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert resp.status_code == 401

    # Expired token
    admin_id = seeded_context["admin_id"]
    expired_token = make_jwt(admin_id, expired=True)  # type: ignore[arg-type]
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert resp.status_code == 401
    assert "expired" in resp.json()["error"]["message"].lower()

    # Wrong issuer
    bad_iss = make_jwt(admin_id, issuer="https://evil.example.com/auth/v1")  # type: ignore[arg-type]
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_iss}"})
    assert resp.status_code == 401

    # Valid token without DB membership
    stranger_token = make_jwt(uuid4())
    resp = await client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {stranger_token}"}
    )
    assert resp.status_code == 403


@pytest.mark.asyncio
async def test_auth_me_returns_authoritative_db_role(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    viewer_id = seeded_context["viewer_id"]
    token = make_jwt(viewer_id)  # type: ignore[arg-type]
    resp = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["role"] == "VIEWER"
    assert body["organization"]["slug"] == "org-alpha"


@pytest.mark.asyncio
async def test_cross_organization_isolation(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    admin_id = seeded_context["admin_id"]
    token = make_jwt(admin_id)  # type: ignore[arg-type]
    headers = {"Authorization": f"Bearer {token}"}

    # List endpoints only return Org A records
    tx_list = (await client.get("/api/v1/transactions", headers=headers)).json()
    refs = {item["reference"] for item in tx_list["items"]}
    assert refs == {"TXN-ALPHA-001", "TXN-ALPHA-002"}
    assert "TXN-BETA-999" not in refs

    # Direct access to Org B transaction, customer, product returns 404
    tx_b1 = seeded_context["tx_b1"]
    cust_b1 = seeded_context["cust_b1"]
    prod_b1 = seeded_context["prod_b1"]
    assert (
        await client.get(f"/api/v1/transactions/{tx_b1.id}", headers=headers)  # type: ignore[attr-defined]
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/customers/{cust_b1.id}", headers=headers)  # type: ignore[attr-defined]
    ).status_code == 404
    assert (
        await client.get(f"/api/v1/products/{prod_b1.id}", headers=headers)  # type: ignore[attr-defined]
    ).status_code == 404

    # Attempting to spoof X-Organization-Id to Org B is rejected
    org_b = seeded_context["org_b"]
    spoof_resp = await client.get(
        "/api/v1/transactions",
        headers={**headers, "X-Organization-Id": str(org_b.id)},  # type: ignore[attr-defined]
    )
    assert spoof_resp.status_code == 403


@pytest.mark.asyncio
async def test_dashboard_metrics_and_alerts(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    token = make_jwt(seeded_context["admin_id"])  # type: ignore[arg-type]
    headers = {"Authorization": f"Bearer {token}"}

    summary_resp = await client.get("/api/v1/dashboard/summary", headers=headers)
    assert summary_resp.status_code == 200
    summary = summary_resp.json()
    # Only tx_a1 (20000 cents) succeeded; tx_a2 (10000 cents) failed
    assert summary["total_revenue_cents"] == 20000
    assert summary["total_transactions"] == 2
    assert summary["succeeded_transactions"] == 1
    assert summary["failed_transactions"] == 1
    assert summary["success_rate_bps"] == 5000
    assert summary["active_customers"] == 2

    alerts_resp = await client.get("/api/v1/dashboard/alerts", headers=headers)
    assert alerts_resp.status_code == 200
    alerts = alerts_resp.json()
    assert len(alerts) == 1
    assert alerts[0]["gateway"] == "PayPulse Gateway"


@pytest.mark.asyncio
async def test_transactions_customers_products_and_validation(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    token = make_jwt(seeded_context["admin_id"])  # type: ignore[arg-type]
    headers = {"Authorization": f"Bearer {token}"}

    # Invalid pagination
    bad_page = await client.get("/api/v1/transactions?page=0", headers=headers)
    assert bad_page.status_code == 422

    bad_size = await client.get("/api/v1/transactions?page_size=200", headers=headers)
    assert bad_size.status_code == 422

    # Invalid filter / sort
    bad_status = await client.get("/api/v1/transactions?status=hacked", headers=headers)
    assert bad_status.status_code == 422

    bad_sort = await client.get("/api/v1/transactions?sort_by=password", headers=headers)
    assert bad_sort.status_code == 422

    # Inverted date range
    now = datetime.now(UTC)
    bad_dates = await client.get(
        "/api/v1/dashboard/summary",
        params={
            "start_date": now.isoformat(),
            "end_date": (now - timedelta(days=5)).isoformat(),
        },
        headers=headers,
    )
    assert bad_dates.status_code == 400

    # Transaction detail includes items and events
    tx_a1 = seeded_context["tx_a1"]
    detail_resp = await client.get(
        f"/api/v1/transactions/{tx_a1.id}",
        headers=headers,  # type: ignore[attr-defined]
    )
    assert detail_resp.status_code == 200
    assert len(detail_resp.json()["items"]) == 1

    # Customer detail
    cust_a1 = seeded_context["cust_a1"]
    cust_resp = await client.get(
        f"/api/v1/customers/{cust_a1.id}",
        headers=headers,  # type: ignore[attr-defined]
    )
    assert cust_resp.status_code == 200
    assert cust_resp.json()["stats"]["total_spent_cents"] == 20000

    # Product detail
    prod_a1 = seeded_context["prod_a1"]
    prod_resp = await client.get(
        f"/api/v1/products/{prod_a1.id}",
        headers=headers,  # type: ignore[attr-defined]
    )
    assert prod_resp.status_code == 200
    assert prod_resp.json()["performance"]["units_sold"] == 2
    assert prod_resp.json()["performance"]["revenue_cents"] == 20000


@pytest.mark.asyncio
async def test_role_enforcement_and_csv_formula_sanitization(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    viewer_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['viewer_id'])}"}  # type: ignore[arg-type]
    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]

    # VIEWER cannot generate report or export CSV
    viewer_post = await client.post(
        "/api/v1/reports",
        json={"title": "Unauthorized Report", "report_type": "revenue_summary"},
        headers=viewer_headers,
    )
    assert viewer_post.status_code == 403

    viewer_export = await client.get("/api/v1/reports/export.csv", headers=viewer_headers)
    assert viewer_export.status_code == 403

    # ADMIN can generate report
    admin_post = await client.post(
        "/api/v1/reports",
        json={"title": "Q4 Revenue Summary", "report_type": "revenue_summary"},
        headers=admin_headers,
    )
    assert admin_post.status_code == 201
    assert admin_post.json()["summary_json"]["total_revenue_cents"] == 20000

    # ADMIN can export CSV and dangerous formula prefix '=' is neutralized with leading quote
    export_resp = await client.get("/api/v1/reports/export.csv", headers=admin_headers)
    assert export_resp.status_code == 200
    assert "'=cmd|' /C calc'!A0" in export_resp.text
