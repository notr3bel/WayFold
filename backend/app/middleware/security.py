import time
import uuid

import structlog
from app.core.logging import get_logger
from app.core.rate_limit import InMemoryRateLimiter
from fastapi import Request, Response, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

logger = get_logger(__name__)

SENSITIVE_PATH_PREFIXES = (
    "/api/v1/auth",
    "/api/v1/reports",
    "/api/v1/intents",
    "/api/v1/workflows",
)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Attach correlation ID, enforce body size limits, and log request completion."""

    def __init__(self, app, max_body_bytes: int = 1_048_576) -> None:  # type: ignore[no-untyped-def]
        super().__init__(app)
        self.max_body_bytes = max_body_bytes

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request.state.correlation_id = correlation_id

        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(
            correlation_id=correlation_id,
            method=request.method,
            path=request.url.path,
        )

        content_length = request.headers.get("content-length")
        if content_length:
            try:
                if int(content_length) > self.max_body_bytes:
                    return JSONResponse(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        content={
                            "error": {
                                "code": "payload_too_large",
                                "message": "Request body exceeds maximum allowed size.",
                                "correlation_id": correlation_id,
                            }
                        },
                    )
            except ValueError:
                pass

        start = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - start) * 1000, 2)

        response.headers["X-Correlation-ID"] = correlation_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"

        logger.info(
            "http_request",
            status_code=response.status_code,
            duration_ms=duration_ms,
        )
        return response


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Apply bounded in-memory sliding-window rate limiting to API routes.

    Uses the direct peer socket address (request.client.host) and does NOT trust
    spoofable proxy headers such as X-Forwarded-For.
    """

    def __init__(
        self,
        app,  # type: ignore[no-untyped-def]
        limiter: InMemoryRateLimiter,
        sensitive_limiter: InMemoryRateLimiter | None = None,
    ) -> None:
        super().__init__(app)
        self.limiter = limiter
        self.sensitive_limiter = sensitive_limiter

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        path = request.url.path
        if path.endswith("/health"):
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"
        is_sensitive = any(path.startswith(prefix) for prefix in SENSITIVE_PATH_PREFIXES)
        active_limiter = (
            self.sensitive_limiter if (is_sensitive and self.sensitive_limiter) else self.limiter
        )
        bucket_key = f"{'sensitive' if is_sensitive else 'general'}:{client_ip}"

        allowed, retry_after = active_limiter.is_allowed(bucket_key)
        if not allowed:
            correlation_id = getattr(request.state, "correlation_id", None)
            return JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                headers={"Retry-After": str(retry_after)},
                content={
                    "error": {
                        "code": "rate_limit_exceeded",
                        "message": "Rate limit exceeded. Please try again later.",
                        "correlation_id": correlation_id,
                    }
                },
            )
        return await call_next(request)
