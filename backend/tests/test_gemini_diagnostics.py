from unittest.mock import AsyncMock

import pytest
import structlog
from app.intelligence.errors import ProviderRateLimitError, ProviderUnavailableError
from app.intelligence.gemini_provider import GeminiIntentProvider
from google.genai import errors as genai_errors


def _make_provider(*, max_retries: int = 1) -> GeminiIntentProvider:
    return GeminiIntentProvider(
        api_key="test-gemini-key-not-real-0000000000000",  # noqa: S106
        model="gemini-flash-lite-latest",
        timeout_seconds=5.0,
        max_retries=max_retries,
    )


def _capture_gemini_api_logs(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, object]]:
    captured: list[dict[str, object]] = []
    from app.intelligence import gemini_provider as gp

    def _fake_warning(event: str, **kwargs: object) -> None:
        captured.append({"event": event, **kwargs})

    monkeypatch.setattr(gp.logger, "warning", _fake_warning)
    return captured


@pytest.mark.asyncio
async def test_400_api_key_invalid_diagnostics(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = _make_provider()
    logs = _capture_gemini_api_logs(monkeypatch)
    err = genai_errors.ClientError(
        400,
        {
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": "API key not valid. Please pass a valid API key.",
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                        "reason": "API_KEY_INVALID",
                    }
                ],
            }
        },
    )
    monkeypatch.setattr(provider._client.aio.models, "generate_content", AsyncMock(side_effect=err))

    with pytest.raises(ProviderUnavailableError) as exc_info:
        await provider.compile_intent("Investigate failed transactions.")

    assert exc_info.value.status_code == 503
    assert exc_info.value.message == "Intent compiler configuration or authentication failed."
    assert len(logs) == 1
    assert logs[0]["event"] == "gemini_api_error"
    assert logs[0]["status_code"] == 400
    assert logs[0]["provider_status"] == "INVALID_ARGUMENT"
    assert logs[0]["provider_reason"] == "API_KEY_INVALID"
    assert logs[0]["error_classification"] == "INVALID_API_KEY"
    assert logs[0]["model"] == "gemini-flash-lite-latest"
    assert logs[0]["attempt"] == 1


@pytest.mark.asyncio
async def test_400_failed_precondition_location_restriction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = _make_provider()
    logs = _capture_gemini_api_logs(monkeypatch)
    err = genai_errors.ClientError(
        400,
        {
            "error": {
                "code": 400,
                "status": "FAILED_PRECONDITION",
                "message": "User location is not supported for the API use.",
            }
        },
    )
    monkeypatch.setattr(provider._client.aio.models, "generate_content", AsyncMock(side_effect=err))

    with pytest.raises(ProviderUnavailableError) as exc_info:
        await provider.compile_intent("Investigate failed transactions.")

    assert exc_info.value.message == "Intent compiler configuration or authentication failed."
    assert len(logs) == 1
    assert logs[0]["provider_status"] == "FAILED_PRECONDITION"
    assert logs[0]["provider_reason"] is None
    assert logs[0]["error_classification"] == "LOCATION_NOT_SUPPORTED"


@pytest.mark.asyncio
async def test_400_invalid_request_classification(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = _make_provider()
    logs = _capture_gemini_api_logs(monkeypatch)
    err = genai_errors.ClientError(
        400,
        {
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": "Invalid JSON schema parameter in request.",
            }
        },
    )
    monkeypatch.setattr(provider._client.aio.models, "generate_content", AsyncMock(side_effect=err))

    with pytest.raises(ProviderUnavailableError):
        await provider.compile_intent("Compare products.")

    assert len(logs) == 1
    assert logs[0]["provider_status"] == "INVALID_ARGUMENT"
    assert logs[0]["error_classification"] == "INVALID_REQUEST_PARAMETERS"


@pytest.mark.asyncio
async def test_403_permission_denied_diagnostics(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = _make_provider()
    logs = _capture_gemini_api_logs(monkeypatch)
    err = genai_errors.ClientError(
        403,
        {
            "error": {
                "code": 403,
                "status": "PERMISSION_DENIED",
                "message": "Caller does not have permission.",
                "details": [{"reason": "API_KEY_SERVICE_BLOCKED"}],
            }
        },
    )
    monkeypatch.setattr(provider._client.aio.models, "generate_content", AsyncMock(side_effect=err))

    with pytest.raises(ProviderUnavailableError):
        await provider.compile_intent("Compare products.")

    assert len(logs) == 1
    assert logs[0]["status_code"] == 403
    assert logs[0]["provider_status"] == "PERMISSION_DENIED"
    assert logs[0]["provider_reason"] == "API_KEY_SERVICE_BLOCKED"
    assert logs[0]["error_classification"] == "API_KEY_SERVICE_BLOCKED"


@pytest.mark.asyncio
async def test_429_resource_exhausted_preserves_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = _make_provider(max_retries=1)
    logs = _capture_gemini_api_logs(monkeypatch)
    monkeypatch.setattr("app.intelligence.gemini_provider.asyncio.sleep", AsyncMock())
    err = genai_errors.ClientError(
        429,
        {
            "error": {
                "code": 429,
                "status": "RESOURCE_EXHAUSTED",
                "message": "Quota exceeded for requests per minute.",
            }
        },
    )
    mock_gen = AsyncMock(side_effect=err)
    monkeypatch.setattr(provider._client.aio.models, "generate_content", mock_gen)

    with pytest.raises(ProviderRateLimitError) as exc_info:
        await provider.compile_intent("Compare products.")

    assert exc_info.value.status_code == 503
    assert exc_info.value.code == "provider_rate_limited"
    assert mock_gen.await_count == 2
    assert len(logs) == 2
    assert [entry["attempt"] for entry in logs] == [1, 2]
    assert all(entry["error_classification"] == "RESOURCE_EXHAUSTED" for entry in logs)


@pytest.mark.asyncio
async def test_404_model_not_found_diagnostics(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = _make_provider()
    logs = _capture_gemini_api_logs(monkeypatch)
    err = genai_errors.ClientError(
        404,
        {
            "error": {
                "code": 404,
                "status": "NOT_FOUND",
                "message": "models/gemini-flash-lite-latest is not found for API version v1beta.",
            }
        },
    )
    monkeypatch.setattr(provider._client.aio.models, "generate_content", AsyncMock(side_effect=err))

    with pytest.raises(ProviderUnavailableError):
        await provider.compile_intent("Compare products.")

    assert len(logs) == 1
    assert logs[0]["status_code"] == 404
    assert logs[0]["provider_status"] == "NOT_FOUND"
    assert logs[0]["error_classification"] == "MODEL_NOT_FOUND"


@pytest.mark.asyncio
async def test_missing_or_malformed_details_handled_safely(monkeypatch: pytest.MonkeyPatch) -> None:
    provider = _make_provider()
    logs = _capture_gemini_api_logs(monkeypatch)
    err = genai_errors.ClientError(400, "malformed non-dict payload")
    monkeypatch.setattr(provider._client.aio.models, "generate_content", AsyncMock(side_effect=err))

    with pytest.raises(ProviderUnavailableError):
        await provider.compile_intent("Compare products.")

    assert len(logs) == 1
    assert logs[0]["status_code"] == 400
    assert logs[0]["provider_status"] is None
    assert logs[0]["provider_reason"] is None
    assert logs[0]["error_classification"] == "UNKNOWN_PROVIDER_ERROR"


@pytest.mark.asyncio
async def test_unexpected_status_and_reason_values_mapped_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    provider = _make_provider()
    logs = _capture_gemini_api_logs(monkeypatch)
    err = genai_errors.ClientError(
        400,
        {
            "error": {
                "code": 400,
                "status": "CUSTOM_UNLISTED_STATUS",
                "message": "Some internal raw provider text.",
                "details": [{"reason": "CUSTOM_UNLISTED_REASON"}],
            }
        },
    )
    monkeypatch.setattr(provider._client.aio.models, "generate_content", AsyncMock(side_effect=err))

    with pytest.raises(ProviderUnavailableError):
        await provider.compile_intent("Compare products.")

    assert len(logs) == 1
    assert logs[0]["provider_status"] == "UNEXPECTED_STATUS"
    assert logs[0]["provider_reason"] == "UNEXPECTED_REASON"
    assert logs[0]["error_classification"] == "UNKNOWN_PROVIDER_ERROR"
    serialized = repr(logs[0])
    assert "CUSTOM_UNLISTED_STATUS" not in serialized
    assert "CUSTOM_UNLISTED_REASON" not in serialized
    assert "Some internal raw provider text" not in serialized


@pytest.mark.asyncio
async def test_simulated_secrets_and_objectives_never_logged(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    provider = GeminiIntentProvider(
        api_key="AIzaSySimulatedSecretKeyValue1234567890",  # noqa: S106
        model="gemini-flash-lite-latest",
        timeout_seconds=5.0,
        max_retries=0,
    )
    err = genai_errors.ClientError(
        400,
        {
            "error": {
                "code": 400,
                "status": "INVALID_ARGUMENT",
                "message": (
                    "API key not valid: AIzaSySimulatedSecretKeyValue1234567890 "
                    "Bearer eyJhbGciOiJFZERTQSJ9.secret postgresql://user:pass@host/db"
                ),
                "details": [{"reason": "API_KEY_INVALID"}],
            }
        },
    )
    monkeypatch.setattr(provider._client.aio.models, "generate_content", AsyncMock(side_effect=err))
    structlog.contextvars.bind_contextvars(correlation_id="corr-test-123")
    try:
        with pytest.raises(ProviderUnavailableError) as exc_info:
            await provider.compile_intent("Sensitive customer objective for Acme Corp")
    finally:
        structlog.contextvars.clear_contextvars()

    captured_out = capsys.readouterr()
    combined = f"{captured_out.out}\n{captured_out.err}\n{exc_info.value.message}"
    for secret_fragment in (
        "AIzaSySimulatedSecretKeyValue",
        "eyJhbGciOiJFZERTQSJ9",
        "postgresql://user:pass",
        "Sensitive customer objective",
        "Acme Corp",
    ):
        assert secret_fragment not in combined
