import asyncio
import random
import time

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
                    logger.warning(
                        "gemini_api_error",
                        status_code=status_code,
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
