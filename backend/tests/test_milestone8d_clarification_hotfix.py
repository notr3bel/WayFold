import asyncio
import time
from dataclasses import replace
from unittest.mock import patch
from uuid import uuid4

import pytest
from app.api.v1.endpoints.intents import get_intent_provider
from app.intelligence.provider import ProviderCompileResult
from app.models.commerce import Customer
from app.schemas.intent import CompiledIntent, IntentType, RelativeTimePreset
from app.services.intent_service import DEFAULT_CLARIFICATION_STORE
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from tests.conftest import make_jwt


class FakeIntentProvider:
    def __init__(self, result: ProviderCompileResult | Exception) -> None:
        self._result = result

    async def compile_intent(self, objective: str) -> ProviderCompileResult:
        if isinstance(self._result, Exception):
            raise self._result
        return self._result


def _override_provider(client: AsyncClient, provider: FakeIntentProvider) -> None:
    app = client._transport.app  # type: ignore[attr-defined]
    app.dependency_overrides[get_intent_provider] = lambda: provider


def _report_clarification_compiled(objective: str = "Generate a report") -> CompiledIntent:
    """Exact structure observed from live Gemini flash-lite on 'Generate a report'."""
    return CompiledIntent(
        intent_type=IntentType.CLARIFICATION_REQUIRED,
        primary_objective=objective,
        requested_capabilities=[IntentType.CLARIFICATION_REQUIRED],
        clarification_field="report_type",
        report_type=None,
        time_preset=None,
        requested_output="workspace_view",
    )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "report_choice",
    ["revenue_summary", "gateway_health", "transaction_ledger"],
)
async def test_phase4_generate_report_all_three_options_resolve_cleanly(
    client: AsyncClient,
    seeded_context: dict[str, object],
    report_choice: str,
) -> None:
    """Error B regression: all 3 report choices resolve to REPORT_GENERATION even when
    provider emitted requested_capabilities=[CLARIFICATION_REQUIRED].
    """
    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]
    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(
                intent=_report_clarification_compiled(),
                provider_model="gemini-flash-lite-latest",
                latency_ms=12,
            )
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Generate a report"},
        headers=admin_headers,
    )
    assert plan_resp.status_code == 200
    plan_body = plan_resp.json()
    assert plan_body["outcome"] == "clarification_required"
    clar = plan_body["clarification"]
    assert clar["missing_field"] == "report_type"
    token = clar["clarification_token"]

    clarify_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": report_choice},
        headers=admin_headers,
    )
    assert clarify_resp.status_code == 200, clarify_resp.text
    clarify_body = clarify_resp.json()
    assert clarify_body["outcome"] == "planned"
    action_ids = [s["action_id"] for s in clarify_body["plan"]["steps"]]
    assert "generate_report" in action_ids
    assert clarify_body["plan"]["status"] in ("planned", "awaiting_approval")

    # Token is consumed after successful planning; replay must be rejected
    replay_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": report_choice},
        headers=admin_headers,
    )
    assert replay_resp.status_code == 400
    assert "expired or not found" in replay_resp.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_phase4_non_report_time_preset_clarification_resolves(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    """Non-report clarification with requested_capabilities=[CLARIFICATION_REQUIRED, REVENUE_ANALYSIS]."""
    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]
    compiled = CompiledIntent(
        intent_type=IntentType.CLARIFICATION_REQUIRED,
        primary_objective="Analyze revenue",
        requested_capabilities=[IntentType.CLARIFICATION_REQUIRED, IntentType.REVENUE_ANALYSIS],
        clarification_field="time_preset",
        time_preset=None,
    )
    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(intent=compiled, provider_model="fake-gemini", latency_ms=9)
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Analyze revenue"},
        headers=admin_headers,
    )
    assert plan_resp.status_code == 200
    token = plan_resp.json()["clarification"]["clarification_token"]

    clarify_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": RelativeTimePreset.LAST_7_DAYS.value},
        headers=admin_headers,
    )
    assert clarify_resp.status_code == 200, clarify_resp.text
    body = clarify_resp.json()
    assert body["outcome"] == "planned"
    assert any(s["action_id"] == "calculate_revenue" for s in body["plan"]["steps"])


@pytest.mark.asyncio
async def test_phase4_compound_intent_clarification_preserves_all_real_capabilities(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    """Compound clarification strips CLARIFICATION_REQUIRED while preserving real sub-intents."""
    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]
    compiled = CompiledIntent(
        intent_type=IntentType.CLARIFICATION_REQUIRED,
        primary_objective="Analyze revenue and compare gateways",
        requested_capabilities=[
            IntentType.CLARIFICATION_REQUIRED,
            IntentType.REVENUE_ANALYSIS,
            IntentType.GATEWAY_COMPARISON,
        ],
        clarification_field="time_preset",
        time_preset=None,
    )
    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(intent=compiled, provider_model="fake-gemini", latency_ms=9)
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Analyze revenue and compare gateways"},
        headers=admin_headers,
    )
    assert plan_resp.status_code == 200
    token = plan_resp.json()["clarification"]["clarification_token"]

    clarify_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": "last_30_days"},
        headers=admin_headers,
    )
    assert clarify_resp.status_code == 200, clarify_resp.text
    action_ids = [s["action_id"] for s in clarify_resp.json()["plan"]["steps"]]
    assert "calculate_revenue" in action_ids
    assert "compare_gateways" in action_ids


@pytest.mark.asyncio
async def test_phase4_unsupported_capability_not_stripped_during_clarification(
    db_session: AsyncSession, seeded_context: dict[str, object]
) -> None:
    """UNSUPPORTED capabilities must remain fail-closed even when CLARIFICATION_REQUIRED is stripped."""
    from app.intelligence.compiler import IntentCompiler
    from app.intelligence.normalization import IntentNormalizer

    compiler = IntentCompiler(provider=None, normalizer=IntentNormalizer(db_session))
    compiled = CompiledIntent(
        intent_type=IntentType.CLARIFICATION_REQUIRED,
        primary_objective="Generate a report and delete all transactions",
        requested_capabilities=[IntentType.CLARIFICATION_REQUIRED, IntentType.UNSUPPORTED],
        clarification_field="report_type",
    )
    norm = await compiler.apply_clarification(
        compiled,
        "report_type",
        "revenue_summary",
        seeded_context["org_a"].id,  # type: ignore[attr-defined]
    )
    assert norm.status == "unsupported"


@pytest.mark.asyncio
async def test_phase4_viewer_denied_on_report_clarification(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    """VIEWER role resolving a report clarification is denied cleanly by RBAC."""
    viewer_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['viewer_id'])}"}  # type: ignore[arg-type]
    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(
                intent=_report_clarification_compiled(),
                provider_model="fake-gemini",
                latency_ms=9,
            )
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Generate a report"},
        headers=viewer_headers,
    )
    assert plan_resp.status_code == 200
    token = plan_resp.json()["clarification"]["clarification_token"]

    clarify_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": "revenue_summary"},
        headers=viewer_headers,
    )
    assert clarify_resp.status_code == 200, clarify_resp.text
    body = clarify_resp.json()
    assert body["outcome"] == "denied"
    assert len(body["denied_reasons"]) >= 1


@pytest.mark.asyncio
async def test_phase4_failed_clarify_preserves_session_for_retry_and_db_failure_recovery(
    client: AsyncClient, db_session: AsyncSession, seeded_context: dict[str, object]
) -> None:
    """Error A regression: transient failure during persistence does not consume the token."""
    org_a = seeded_context["org_a"]
    db_session.add_all(
        [
            Customer(
                id=uuid4(),
                organization_id=org_a.id,  # type: ignore[attr-defined]
                name="Alex Mercer",
                email="alex.m@alpha.test",
                status="active",
            ),
            Customer(
                id=uuid4(),
                organization_id=org_a.id,  # type: ignore[attr-defined]
                name="Alex Rivera",
                email="alex.r@alpha.test",
                status="active",
            ),
        ]
    )
    await db_session.commit()

    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]
    compiled = CompiledIntent(
        intent_type=IntentType.CUSTOMER_INSPECTION,
        primary_objective="Show Alex's profile",
        customer_query="Alex",
    )
    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(intent=compiled, provider_model="fake-gemini", latency_ms=8)
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Show Alex's customer details"},
        headers=admin_headers,
    )
    assert plan_resp.status_code == 200
    clar = plan_resp.json()["clarification"]
    token = clar["clarification_token"]
    choice_val = clar["choices"][0]["value"]

    with patch(
        "app.repositories.workflow_repository.WorkflowRepository.create_workflow_plan",
        side_effect=RuntimeError("Transient DB write failure"),
    ):
        with pytest.raises(RuntimeError, match="Transient DB write failure"):
            await client.post(
                "/api/v1/intents/clarify",
                json={"clarification_token": token, "selected_value": choice_val},
                headers=admin_headers,
            )

    retry_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": choice_val},
        headers=admin_headers,
    )
    assert retry_resp.status_code == 200, retry_resp.text
    assert retry_resp.json()["outcome"] == "planned"


@pytest.mark.asyncio
async def test_phase4_expired_unknown_cross_user_and_cross_tenant_isolation(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    """Expired, unknown, cross-user, and cross-tenant attempts return 400 and never consume owner's token."""
    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]
    viewer_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['viewer_id'])}"}  # type: ignore[arg-type]
    org_b_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['other_org_user_id'])}"}  # type: ignore[arg-type]

    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(
                intent=_report_clarification_compiled(),
                provider_model="fake-gemini",
                latency_ms=8,
            )
        ),
    )

    # 1. Unknown token
    unknown = await client.post(
        "/api/v1/intents/clarify",
        json={
            "clarification_token": "nonexistent-token-12345",
            "selected_value": "revenue_summary",
        },
        headers=admin_headers,
    )
    assert unknown.status_code == 400

    # 2. Valid token created for Org A Admin
    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Generate a report"},
        headers=admin_headers,
    )
    token = plan_resp.json()["clarification"]["clarification_token"]

    # Cross-user (Org A Viewer) & Cross-tenant (Org B Admin) rejected without consuming token
    for headers in (viewer_headers, org_b_headers):
        resp = await client.post(
            "/api/v1/intents/clarify",
            json={"clarification_token": token, "selected_value": "revenue_summary"},
            headers=headers,
        )
        assert resp.status_code == 400

    # Owner can still resolve cleanly
    ok = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": "revenue_summary"},
        headers=admin_headers,
    )
    assert ok.status_code == 200
    assert ok.json()["outcome"] == "planned"

    # 3. Expired token rejected
    plan_resp2 = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Generate a report"},
        headers=admin_headers,
    )
    expired_token = plan_resp2.json()["clarification"]["clarification_token"]
    with DEFAULT_CLARIFICATION_STORE._lock:
        DEFAULT_CLARIFICATION_STORE._entries[expired_token] = replace(
            DEFAULT_CLARIFICATION_STORE._entries[expired_token],
            expires_at=time.monotonic() - 1.0,
        )

    exp_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": expired_token, "selected_value": "revenue_summary"},
        headers=admin_headers,
    )
    assert exp_resp.status_code == 400
    assert "expired or not found" in exp_resp.json()["error"]["message"].lower()


@pytest.mark.asyncio
async def test_phase4_concurrent_duplicate_submission_and_cancellation_recovery(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    """Concurrent double-submit rejects second caller cleanly without double-creating;
    CancelledError releases the in-flight claim so subsequent retry succeeds.
    """
    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]
    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(
                intent=_report_clarification_compiled(),
                provider_model="fake-gemini",
                latency_ms=8,
            )
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Generate a report"},
        headers=admin_headers,
    )
    token = plan_resp.json()["clarification"]["clarification_token"]

    # First test cancellation recovery (Starlette BaseHTTPMiddleware wraps CancelledError as RuntimeError)
    with patch(
        "app.intelligence.compiler.IntentCompiler.apply_clarification",
        side_effect=asyncio.CancelledError(),
    ):
        with pytest.raises((asyncio.CancelledError, RuntimeError)):
            await client.post(
                "/api/v1/intents/clarify",
                json={"clarification_token": token, "selected_value": "revenue_summary"},
                headers=admin_headers,
            )

    # Now simulate two concurrent requests with a small delay in apply_clarification
    from app.intelligence.compiler import IntentCompiler

    orig_apply = IntentCompiler.apply_clarification

    async def slow_apply(self, compiled, missing_field, selected_value, organization_id):
        await asyncio.sleep(0.05)
        return await orig_apply(self, compiled, missing_field, selected_value, organization_id)

    with patch.object(IntentCompiler, "apply_clarification", slow_apply):
        r1, r2 = await asyncio.gather(
            client.post(
                "/api/v1/intents/clarify",
                json={"clarification_token": token, "selected_value": "revenue_summary"},
                headers=admin_headers,
            ),
            client.post(
                "/api/v1/intents/clarify",
                json={"clarification_token": token, "selected_value": "revenue_summary"},
                headers=admin_headers,
            ),
        )

    statuses = sorted([r1.status_code, r2.status_code])
    assert statuses == [200, 400]


@pytest.mark.asyncio
async def test_phase4_sequential_chained_clarification_lifecycle(
    client: AsyncClient, db_session: AsyncSession, seeded_context: dict[str, object]
) -> None:
    """When resolving clarification #1 yields clarification #2 (e.g. customer disambiguation
    followed by report_type), token #1 is consumed and token #2 resolves to planned.
    """
    org_a = seeded_context["org_a"]
    db_session.add_all(
        [
            Customer(
                id=uuid4(),
                organization_id=org_a.id,  # type: ignore[attr-defined]
                name="Jordan One",
                email="jordan1@alpha.test",
                status="active",
            ),
            Customer(
                id=uuid4(),
                organization_id=org_a.id,  # type: ignore[attr-defined]
                name="Jordan Two",
                email="jordan2@alpha.test",
                status="active",
            ),
        ]
    )
    await db_session.commit()

    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]
    compiled = CompiledIntent(
        intent_type=IntentType.CLARIFICATION_REQUIRED,
        primary_objective="Analyze Jordan and generate a report",
        requested_capabilities=[IntentType.CLARIFICATION_REQUIRED, IntentType.REPORT_GENERATION],
        clarification_field="report_type",
        customer_query="Jordan",
        time_preset=RelativeTimePreset.LAST_30_DAYS,
    )
    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(intent=compiled, provider_model="fake-gemini", latency_ms=8)
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Analyze Jordan and generate a report"},
        headers=admin_headers,
    )
    assert plan_resp.status_code == 200
    token1 = plan_resp.json()["clarification"]["clarification_token"]

    # Step 1 resolves report_type, normalizer then sees ambiguous customer "Jordan" -> clarification #2
    clar1 = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token1, "selected_value": "revenue_summary"},
        headers=admin_headers,
    )
    assert clar1.status_code == 200, clar1.text
    body1 = clar1.json()
    assert body1["outcome"] == "clarification_required"
    assert body1["clarification"]["missing_field"] == "customer_id"
    token2 = body1["clarification"]["clarification_token"]
    assert token2 != token1

    # Token #1 was consumed when clarification #2 was issued
    replay1 = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token1, "selected_value": "revenue_summary"},
        headers=admin_headers,
    )
    assert replay1.status_code == 400

    # Token #2 resolves to planned
    clar2 = await client.post(
        "/api/v1/intents/clarify",
        json={
            "clarification_token": token2,
            "selected_value": body1["clarification"]["choices"][0]["value"],
        },
        headers=admin_headers,
    )
    assert clar2.status_code == 200, clar2.text
    assert clar2.json()["outcome"] == "planned"


@pytest.mark.asyncio
async def test_phase4_invalid_choice_preserves_original_ttl_and_allows_retry(
    client: AsyncClient, seeded_context: dict[str, object]
) -> None:
    """Invalid clarification choice returns 400, preserves original TTL unchanged, and allows valid retry."""
    admin_headers = {"Authorization": f"Bearer {make_jwt(seeded_context['admin_id'])}"}  # type: ignore[arg-type]
    _override_provider(
        client,
        FakeIntentProvider(
            ProviderCompileResult(
                intent=_report_clarification_compiled(),
                provider_model="fake-gemini",
                latency_ms=8,
            )
        ),
    )

    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Generate a report"},
        headers=admin_headers,
    )
    assert plan_resp.status_code == 200
    token = plan_resp.json()["clarification"]["clarification_token"]

    with DEFAULT_CLARIFICATION_STORE._lock:
        original_expires_at = DEFAULT_CLARIFICATION_STORE._entries[token].expires_at

    bad_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": "not_a_real_report"},
        headers=admin_headers,
    )
    assert bad_resp.status_code == 400

    with DEFAULT_CLARIFICATION_STORE._lock:
        preserved_expires_at = DEFAULT_CLARIFICATION_STORE._entries[token].expires_at
    assert preserved_expires_at == original_expires_at

    good_resp = await client.post(
        "/api/v1/intents/clarify",
        json={"clarification_token": token, "selected_value": "gateway_health"},
        headers=admin_headers,
    )
    assert good_resp.status_code == 200, good_resp.text
    assert good_resp.json()["outcome"] == "planned"
