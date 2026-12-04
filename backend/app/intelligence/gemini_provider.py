import asyncio
import random
import re
import time
from dataclasses import dataclass
from typing import Any

from app.core.logging import get_logger
from app.intelligence.errors import (
    MalformedProviderOutputError,
    ProviderRateLimitError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)
from app.intelligence.prompts import SYSTEM_INSTRUCTION
from app.intelligence.provider import ProviderCompileResult
from app.schemas.intent import CompiledIntent
from google import genai
from google.genai import errors as genai_errors
from google.genai import types
from pydantic import ValidationError

logger = get_logger(__name__)


def _strip_additional_properties(schema: dict) -> dict:
    """Remove additionalProperties keys unsupported by Gemini response_json_schema."""
    cleaned: dict = {}
    for k, v in schema.items():
        if k == "additionalProperties":
            continue
        if isinstance(v, dict):
            cleaned[k] = _strip_additional_properties(v)
        elif isinstance(v, list):
            cleaned[k] = [
                _strip_additional_properties(item) if isinstance(item, dict) else item for item in v
            ]
        else:
            cleaned[k] = v
    return cleaned


_GEMINI_INTENT_SCHEMA = _strip_additional_properties(CompiledIntent.model_json_schema())

_ALLOWED_PROVIDER_STATUSES = frozenset(
    {
        "INVALID_ARGUMENT",
        "FAILED_PRECONDITION",
        "PERMISSION_DENIED",
        "UNAUTHENTICATED",
        "RESOURCE_EXHAUSTED",
        "NOT_FOUND",
    }
)

_ALLOWED_PROVIDER_REASONS = frozenset(
    {
        "API_KEY_INVALID",
        "API_KEY_SERVICE_BLOCKED",
        "API_KEY_IP_ADDRESS_BLOCKED",
        "API_KEY_HTTP_REFERRER_BLOCKED",
        "FAILED_PRECONDITION",
        "INVALID_ARGUMENT",
        "PERMISSION_DENIED",
        "UNAUTHENTICATED",
        "RESOURCE_EXHAUSTED",
        "NOT_FOUND",
    }
)

_FREE_TIER_REGION_RE = re.compile(r"free[\s_-]*tier.*(not available|region|location)", re.I)
_LOCATION_UNSUPPORTED_RE = re.compile(
    r"(user\s+location|location|region|country)\s+is\s+not\s+supported", re.I
)
_BILLING_REQUIRED_RE = re.compile(r"\b(billing|enable\s+billing|billing\s+account)\b", re.I)
_INVALID_API_KEY_RE = re.compile(r"(api[\s_-]*key\s+not\s+valid|invalid\s+api\s+key)", re.I)
_MODEL_NOT_FOUND_RE = re.compile(r"(models?/[^\s]+\s+is\s+not\s+found|model\s+not\s+found)", re.I)
_INVALID_PARAMS_RE = re.compile(r"(invalid\s+argument|invalid\s+value|schema|parameter)", re.I)


@dataclass(frozen=True, slots=True)
class _ProviderErrorDiagnostics:
    provider_status: str | None
    provider_reason: str | None
    error_classification: str


def _extract_provider_diagnostics(
    exc: genai_errors.APIError, status_code: int | None
) -> _ProviderErrorDiagnostics:
    """Safely extract allowlisted Gemini status/reason codes without logging raw messages or secrets."""
    details_obj: Any = getattr(exc, "details", None)
    nested_error = (
        details_obj.get("error")
        if isinstance(details_obj, dict) and isinstance(details_obj.get("error"), dict)
        else {}
    )

    raw_status = getattr(exc, "status", None) or nested_error.get("status")
    provider_status: str | None = None
    if isinstance(raw_status, str):
        norm_status = raw_status.strip().upper()
        if norm_status:
            provider_status = (
                norm_status if norm_status in _ALLOWED_PROVIDER_STATUSES else "UNEXPECTED_STATUS"
            )

    raw_reason: str | None = None
    candidate_lists: list[Any] = []
    if isinstance(nested_error.get("details"), list):
        candidate_lists.append(nested_error["details"])
    if isinstance(details_obj, dict) and isinstance(details_obj.get("details"), list):
        candidate_lists.append(details_obj["details"])

    for entry_list in candidate_lists:
        for item in entry_list:
            if isinstance(item, dict) and isinstance(item.get("reason"), str):
                candidate = item["reason"].strip().upper()
                if candidate:
                    raw_reason = candidate
                    break
        if raw_reason:
            break

    provider_reason: str | None = None
    if raw_reason:
        provider_reason = (
            raw_reason if raw_reason in _ALLOWED_PROVIDER_REASONS else "UNEXPECTED_REASON"
        )

    # Inspect message in memory only for coarse classification; never log the raw message.
    raw_msg = getattr(exc, "message", None)
    if not isinstance(raw_msg, str):
        nested_msg = nested_error.get("message")
        raw_msg = nested_msg if isinstance(nested_msg, str) else ""

    if provider_reason in (
        "API_KEY_INVALID",
        "API_KEY_SERVICE_BLOCKED",
        "API_KEY_IP_ADDRESS_BLOCKED",
        "API_KEY_HTTP_REFERRER_BLOCKED",
    ):
        classification = (
            "INVALID_API_KEY" if provider_reason == "API_KEY_INVALID" else provider_reason
        )
    elif _INVALID_API_KEY_RE.search(raw_msg):
        classification = "INVALID_API_KEY"
    elif _FREE_TIER_REGION_RE.search(raw_msg):
        classification = "FREE_TIER_REGION_UNSUPPORTED"
    elif _LOCATION_UNSUPPORTED_RE.search(raw_msg):
        classification = "LOCATION_NOT_SUPPORTED"
    elif _BILLING_REQUIRED_RE.search(raw_msg):
        classification = "BILLING_REQUIRED"
    elif (
        status_code == 404 or provider_status == "NOT_FOUND" or _MODEL_NOT_FOUND_RE.search(raw_msg)
    ):
        classification = "MODEL_NOT_FOUND"
    elif status_code == 429 or provider_status == "RESOURCE_EXHAUSTED":
        classification = "RESOURCE_EXHAUSTED"
    elif status_code == 403 or provider_status == "PERMISSION_DENIED":
        classification = "PERMISSION_DENIED"
    elif status_code == 401 or provider_status == "UNAUTHENTICATED":
        classification = "UNAUTHENTICATED"
    elif status_code == 400 and (
        provider_status == "INVALID_ARGUMENT" or _INVALID_PARAMS_RE.search(raw_msg)
    ):
        classification = "INVALID_REQUEST_PARAMETERS"
    elif status_code == 400 and provider_status == "FAILED_PRECONDITION":
        classification = "FAILED_PRECONDITION"
    else:
        classification = "UNKNOWN_PROVIDER_ERROR"

    return _ProviderErrorDiagnostics(
        provider_status=provider_status,
        provider_reason=provider_reason,
        error_classification=classification,
    )


class GeminiIntentProvider:
    """Async Google Gen AI SDK intent compiler with bounded retries, concurrency, and timeouts."""

    def __init__(
        self,
        *,
        api_key: str,
        model: str = "gemini-flash-lite-latest",
        timeout_seconds: float = 15.0,
        max_retries: int = 2,
        max_output_tokens: int = 1024,
        max_concurrency: int = 10,
    ) -> None:
        if not api_key or api_key.startswith("your-"):
            raise ProviderUnavailableError("Gemini API key is not configured.")
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._timeout_seconds = timeout_seconds
        self._max_retries = max_retries
        self._max_output_tokens = max_output_tokens
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def compile_intent(self, objective: str) -> ProviderCompileResult:
        overall_deadline = time.monotonic() + (self._timeout_seconds * (self._max_retries + 1))

        async with self._semaphore:
            last_error: Exception | None = None
            for attempt in range(self._max_retries + 1):
                remaining = overall_deadline - time.monotonic()
                if remaining <= 0:
                    raise ProviderTimeoutError()

                attempt_timeout = min(self._timeout_seconds, remaining)
                started = time.perf_counter()
                try:
                    response = await asyncio.wait_for(
                        self._client.aio.models.generate_content(
                            model=self._model,
                            contents=objective,
                            config=types.GenerateContentConfig(
                                system_instruction=SYSTEM_INSTRUCTION,
                                response_mime_type="application/json",
                                response_json_schema=_GEMINI_INTENT_SCHEMA,
                                temperature=0.0,
                                max_output_tokens=self._max_output_tokens,
                            ),
                        ),
                        timeout=attempt_timeout,
                    )
                    latency_ms = max(1, int((time.perf_counter() - started) * 1000))
                    raw_text = response.text or ""
                    try:
                        compiled = CompiledIntent.model_validate_json(raw_text)
                    except ValidationError as exc:
                        logger.warning(
                            "gemini_malformed_structured_output",
                            error_type=type(exc).__name__,
                        )
                        raise MalformedProviderOutputError() from exc

                    usage = getattr(response, "usage_metadata", None)
                    in_tokens = getattr(usage, "prompt_token_count", None)
                    out_tokens = getattr(usage, "candidates_token_count", None)

                    logger.info(
                        "gemini_compile_success",
                        model=self._model,
                        latency_ms=latency_ms,
                        input_tokens=in_tokens,
                        output_tokens=out_tokens,
                    )
                    return ProviderCompileResult(
                        intent=compiled,
                        provider_model=self._model,
                        latency_ms=latency_ms,
                        input_tokens=in_tokens,
                        output_tokens=out_tokens,
                    )
                except asyncio.CancelledError:
                    raise
                except MalformedProviderOutputError:
                    raise
                except TimeoutError as exc:
                    last_error = exc
                    logger.warning("gemini_attempt_timeout", attempt=attempt + 1)
                except genai_errors.APIError as exc:
                    last_error = exc
                    status_code = getattr(exc, "code", None)
                    diag = _extract_provider_diagnostics(exc, status_code)
                    logger.warning(
                        "gemini_api_error",
                        status_code=status_code,
                        provider_status=diag.provider_status,
                        provider_reason=diag.provider_reason,
                        error_classification=diag.error_classification,
                        model=self._model,
                        attempt=attempt + 1,
                    )
                    # Do not retry auth, permission, not-found, or invalid-request errors
                    if status_code in (400, 401, 403, 404):
                        raise ProviderUnavailableError(
                            "Intent compiler configuration or authentication failed."
                        ) from exc
                    if status_code == 429 and attempt >= self._max_retries:
                        raise ProviderRateLimitError() from exc
                except Exception as exc:
                    last_error = exc
                    logger.warning(
                        "gemini_unexpected_error",
                        error_type=type(exc).__name__,
                        attempt=attempt + 1,
                    )
                    if attempt >= self._max_retries:
                        raise ProviderUnavailableError() from exc

                if attempt < self._max_retries:
                    backoff = (0.5 * (2**attempt)) + random.uniform(0.05, 0.35)  # noqa: S311
                    if time.monotonic() + backoff >= overall_deadline:
                        break
                    await asyncio.sleep(backoff)

            if isinstance(last_error, TimeoutError):
                raise ProviderTimeoutError()
            if (
                isinstance(last_error, genai_errors.APIError)
                and getattr(last_error, "code", None) == 429
            ):
                raise ProviderRateLimitError()
            raise ProviderUnavailableError()
