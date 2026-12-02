from uuid import UUID, uuid4

import pytest
from app.core.security import OrgRole
from app.execution.workspace_composer import compose_workspace_contract
from app.models.operations import WorkflowRun, WorkflowStep
from app.schemas.artifacts import (
    FailureAnalysisResult,
    ProductComparisonResult,
    WorkspaceCompositionResult,
)
from app.schemas.intent import (
    CompiledIntent,
    IntentType,
    OutputFormat,
    RankingMetric,
    RelativeTimePreset,
)
from httpx import AsyncClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from tests.conftest import make_jwt
from tests.test_milestone3_execution import _seed_execution_data, _set_fake_compile


def test_workspace_contract_rejects_unknown_component_type() -> None:
    with pytest.raises(ValidationError):
        WorkspaceCompositionResult.model_validate(
            {
                "schema_version": "2.0",
                "requested_output": "workspace_view",
                "sections": [
                    {
                        "component_id": "bad",
                        "component_type": "arbitrary_eval_widget",
                        "title": "Bad",
                        "source_artifact": "failure_analysis",
                        "source_step_key": "failure_analysis",
                    }
                ],
                "components": [],
                "available_artifacts": ["failure_analysis"],
            }
        )


def test_deterministic_layout_composition_and_role_contextual_actions() -> None:
    wf_id = uuid4()
    fa = FailureAnalysisResult(
        total_transactions_in_scope=10,
        failed_transaction_count=0,
        failure_rate_bps=0,
        affected_customer_count=0,
        affected_amount_cents=0,
    )
    ws_admin = compose_workspace_contract(
        workflow_id=wf_id,
        objective="Investigate failures",
        intent_type="FAILURE_INVESTIGATION",
        time_label="Last 7 days",
        role=OrgRole.ADMIN,
        requested_output="workspace_view",
        upstream_artifacts={"failure_analysis": fa},
    )
    assert ws_admin.layout_variant == "investigation"
    assert ws_admin.sections[0].component_type == "failure_investigation_findings"
    assert ws_admin.sections[0].empty_state_message is not None
    assert any(a.action_key == "compare_gateways" for a in ws_admin.contextual_actions)

    ws_viewer = compose_workspace_contract(
        workflow_id=wf_id,
        objective="Compare products",
        intent_type="PRODUCT_COMPARISON",
        time_label="Last 30 days",
        role=OrgRole.VIEWER,
        requested_output="workspace_view",
        upstream_artifacts={
            "product_comparison": ProductComparisonResult(
                ranking_metric="revenue",
                compared_count=0,
                total_period_revenue_cents=0,
                products=[],
            )
        },
    )
    assert ws_viewer.layout_variant == "comparison"
    assert not any(a.requires_approval for a in ws_viewer.contextual_actions)


@pytest.mark.asyncio
async def test_workspace_restoration_gateway_comparison_and_sse_streaming(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    other_headers = {"Authorization": f"Bearer {make_jwt(seed['other_admin_id'])}"}  # type: ignore[arg-type]

    # 1. Unauthenticated SSE stream -> 401
    unauth_stream = await client.post(f"/api/v1/workflows/{uuid4()}/execute/stream")
    assert unauth_stream.status_code == 401

    # 2. Gateway comparison via authenticated SSE stream
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.GATEWAY_COMPARISON,
            primary_objective="Compare payment gateway success rates this month",
            time_preset=RelativeTimePreset.THIS_MONTH,
            requested_output=OutputFormat.WORKSPACE_VIEW,
        ),
    )
    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Compare payment gateway success rates this month"},
        headers=headers,
    )
    assert plan_resp.status_code == 200
    wf_id = plan_resp.json()["plan"]["workflow_id"]

    stream_resp = await client.post(
        f"/api/v1/workflows/{wf_id}/execute/stream",
        headers=headers,
    )
    assert stream_resp.status_code == 200
    assert "text/event-stream" in stream_resp.headers["content-type"]
    assert "workflow.accepted" in stream_resp.text
    assert "workflow.started" in stream_resp.text
    assert "step.started" in stream_resp.text
    assert "step.completed" in stream_resp.text
    assert "workflow.execution_completed" in stream_resp.text

    # 3. Restore adaptive workspace via GET /workspace
    ws_resp = await client.get(f"/api/v1/workflows/{wf_id}/workspace", headers=headers)
    assert ws_resp.status_code == 200
    ws_body = ws_resp.json()
    assert ws_body["status"] == "completed"
    assert ws_body["workspace"]["schema_version"] == "2.0"
    assert ws_body["workspace"]["layout_variant"] == "comparison"
    assert "gateway_comparison" in ws_body["artifacts"]

    # 4. Cross-tenant workspace access denied (404)
    cross_ws = await client.get(f"/api/v1/workflows/{wf_id}/workspace", headers=other_headers)
    assert cross_ws.status_code == 404

    # 5. Legacy v1.0 workspace_contract reconstruction compatibility
    from uuid import UUID

    run = (
        await db_session.execute(select(WorkflowRun).where(WorkflowRun.id == UUID(wf_id)))
    ).scalar_one()
    run.results_json = {"workspace_contract": None}
    await db_session.commit()

    reconstructed = await client.get(f"/api/v1/workflows/{wf_id}/workspace", headers=headers)
    assert reconstructed.status_code == 200
    assert reconstructed.json()["workspace"]["schema_version"] == "2.0"
    assert len(reconstructed.json()["workspace"]["sections"]) >= 1


@pytest.mark.asyncio
async def test_empty_period_workspace_no_division_by_zero(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.PRODUCT_COMPARISON,
            primary_objective="Compare top products in empty window",
            time_preset=RelativeTimePreset.EXPLICIT,
            explicit_start_date="2020-01-01",
            explicit_end_date="2020-01-05",
            ranking_metric=RankingMetric.REVENUE,
            ranking_limit=3,
        ),
    )
    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Compare top products in empty window"},
        headers=headers,
    )
    wf_id = plan_resp.json()["plan"]["workflow_id"]
    exec_resp = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=headers)
    assert exec_resp.status_code == 200
    assert exec_resp.json()["status"] == "completed"

    ws_resp = await client.get(f"/api/v1/workflows/{wf_id}/workspace", headers=headers)
    assert ws_resp.status_code == 200
    assert ws_resp.json()["artifacts"]["product_comparison"]["compared_count"] == 0


@pytest.mark.asyncio
async def test_legacy_report_export_endpoint_normalized_and_downloadable(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    seed = await _seed_execution_data(db_session)
    admin_headers = {"Authorization": f"Bearer {make_jwt(seed['admin_id'])}"}  # type: ignore[arg-type]
    viewer_headers = {"Authorization": f"Bearer {make_jwt(seed['viewer_id'])}"}  # type: ignore[arg-type]

    _set_fake_compile(
        client,
        CompiledIntent(
            intent_type=IntentType.REPORT_GENERATION,
            primary_objective="Generate a revenue report for the previous calendar month",
            time_preset=RelativeTimePreset.PREVIOUS_CALENDAR_MONTH,
            requested_output=OutputFormat.SUMMARY_REPORT,
        ),
    )
    plan_resp = await client.post(
        "/api/v1/intents/plan",
        json={"objective": "Generate a revenue report for the previous calendar month"},
        headers=admin_headers,
    )
    wf_id = plan_resp.json()["plan"]["workflow_id"]
    await client.post(f"/api/v1/workflows/{wf_id}/approve", headers=admin_headers)
    exec_resp = await client.post(f"/api/v1/workflows/{wf_id}/execute", headers=admin_headers)
    assert exec_resp.status_code == 200

    # Simulate historical persisted artifact with stale /api/v1/reports/export URL
    step = (
        await db_session.execute(
            select(WorkflowStep).where(
                WorkflowStep.workflow_run_id == UUID(wf_id),
                WorkflowStep.action_name == "generate_report",
            )
        )
    ).scalar_one()
    stale_output = dict(step.output_json)  # type: ignore[arg-type]
    stale_output["export_endpoint"] = (
        "/api/v1/reports/export?start_date=2026-11-01&end_date=2026-11-30"
    )
    step.output_json = stale_output
    await db_session.commit()

    ws_resp = await client.get(f"/api/v1/workflows/{wf_id}/workspace", headers=admin_headers)
    assert ws_resp.status_code == 200
    export_ep = ws_resp.json()["artifacts"]["report_record"]["export_endpoint"]
    assert export_ep.startswith("/api/v1/reports/export.csv?")

    # Authenticated ADMIN CSV download succeeds with 200
    csv_resp = await client.get(export_ep, headers=admin_headers)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]
    assert "Reference,Occurred At (UTC)" in csv_resp.text

    # Unauthenticated -> 401, VIEWER -> 403
    unauth_csv = await client.get(export_ep)
    assert unauth_csv.status_code == 401
    viewer_csv = await client.get(export_ep, headers=viewer_headers)
    assert viewer_csv.status_code == 403
