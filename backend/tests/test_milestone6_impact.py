from pathlib import Path

import pytest
from app.api.v1.endpoints import intents as intents_endpoint
from app.schemas.benchmark import BenchmarkEvidenceBundle
from httpx import AsyncClient
from tests.conftest import make_jwt


def test_packaged_impact_evidence_matches_docs_artifact() -> None:
    docs_path = intents_endpoint._IMPACT_EVIDENCE_PATH
    packaged_path = intents_endpoint._FALLBACK_IMPACT_EVIDENCE_PATH
    assert packaged_path.is_file(), f"Missing packaged impact evidence: {packaged_path}"
    if docs_path.is_file():
        docs_raw = docs_path.read_text(encoding="utf-8")
        packaged_raw = packaged_path.read_text(encoding="utf-8")
        assert packaged_raw == docs_raw, (
            "Packaged backend/app/data/impact_evidence.json diverged from docs/benchmarks/impact_evidence.json"
        )
    bundle = BenchmarkEvidenceBundle.model_validate_json(packaged_path.read_text(encoding="utf-8"))
    assert len(bundle.scenarios) >= 5


@pytest.mark.asyncio
async def test_impact_evidence_requires_auth(client: AsyncClient) -> None:
    res = await client.get("/api/v1/intents/impact-evidence")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_impact_evidence_returns_validated_bundle_and_handles_missing(
    client: AsyncClient, seeded_context: dict, monkeypatch: pytest.MonkeyPatch
) -> None:
    token = make_jwt(seeded_context["admin_id"], email="admin@acme.com")
    res = await client.get(
        "/api/v1/intents/impact-evidence",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    body = res.json()
    assert body["available"] is True
    assert len(body["evidence"]["scenarios"]) >= 5
    serialized = res.text.lower()
    assert "gemini_api_key" not in serialized
    assert "database_url" not in serialized

    # Verify interaction reduction formula consistency on comparable scenarios
    for sc in body["evidence"]["scenarios"]:
        if sc["manual_interactions"] and sc["intent_interactions"] is not None:
            expected = round(
                (
                    (sc["manual_interactions"] - sc["intent_interactions"])
                    / sc["manual_interactions"]
                )
                * 100.0,
                2,
            )
            assert sc["interaction_reduction_pct"] == expected

    assert intents_endpoint._FALLBACK_IMPACT_EVIDENCE_PATH.is_file()

    # Missing artifact path -> honest unavailable response
    monkeypatch.setattr(
        intents_endpoint,
        "_IMPACT_EVIDENCE_PATH",
        Path("nonexistent_impact_evidence.json"),
    )
    monkeypatch.setattr(
        intents_endpoint,
        "_FALLBACK_IMPACT_EVIDENCE_PATH",
        Path("nonexistent_impact_evidence.json"),
    )
    missing_res = await client.get(
        "/api/v1/intents/impact-evidence",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert missing_res.status_code == 200
    assert missing_res.json() == {"available": False, "evidence": None}
