import pytest
from app.workflows.registry import DEFAULT_ACTION_REGISTRY
from httpx import AsyncClient
from tests.conftest import make_jwt


@pytest.mark.asyncio
async def test_studio_metadata_requires_authentication(client: AsyncClient) -> None:
    res = await client.get("/api/v1/intents/studio-metadata")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_studio_metadata_admin_and_viewer_rbacs(
    client: AsyncClient, seeded_context: dict
) -> None:
    admin_token = make_jwt(seeded_context["admin_id"], email="admin@acme.com")
    admin_res = await client.get(
        "/api/v1/intents/studio-metadata",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_res.status_code == 200
    admin_body = admin_res.json()

    assert admin_body["engine"]["registered_action_count"] == len(DEFAULT_ACTION_REGISTRY)
    assert admin_body["engine"]["effective_role"] == "ADMIN"
    assert admin_body["engine"]["available_action_count"] == len(DEFAULT_ACTION_REGISTRY)
    assert admin_body["engine"]["approval_controlled_count"] >= 1
    assert admin_body["engine"]["max_workflow_steps"] >= 1
    assert admin_body["engine"]["max_workflow_edges"] >= 1

    caps = {c["action_id"]: c for c in admin_body["capabilities"]}
    assert caps["generate_report"]["requires_approval"] is True
    assert caps["generate_report"]["is_read_only"] is False
    assert caps["analyze_failures"]["fallback_action_id"] == "analyze_failures_fallback"
    assert all(c["available_for_current_role"] is True for c in admin_body["capabilities"])

    # Ensure no sensitive keys or raw prompts leak in payload
    serialized = admin_res.text.lower()
    assert "gemini_api_key" not in serialized
    assert "database_url" not in serialized

    viewer_token = make_jwt(seeded_context["viewer_id"], email="viewer@acme.com")
    viewer_res = await client.get(
        "/api/v1/intents/studio-metadata",
        headers={"Authorization": f"Bearer {viewer_token}"},
    )
    assert viewer_res.status_code == 200
    viewer_body = viewer_res.json()

    assert viewer_body["engine"]["effective_role"] == "VIEWER"
    assert viewer_body["engine"]["available_action_count"] < len(DEFAULT_ACTION_REGISTRY)

    viewer_caps = {c["action_id"]: c for c in viewer_body["capabilities"]}
    assert viewer_caps["query_transactions"]["available_for_current_role"] is True
    assert viewer_caps["query_transactions"]["restriction_reason"] is None
    assert viewer_caps["generate_report"]["available_for_current_role"] is False
    assert "VIEWER" in (viewer_caps["generate_report"]["restriction_reason"] or "")
    assert viewer_caps["analyze_failures"]["available_for_current_role"] is False
