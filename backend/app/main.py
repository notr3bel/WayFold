from contextlib import asynccontextmanager

from app.api.v1.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.rate_limit import InMemoryRateLimiter
from app.db.session import get_engine
from app.middleware.security import RateLimitMiddleware, RequestContextMiddleware
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):  # type: ignore[no-untyped-def]
    logger = get_logger(__name__)
    cfg = get_settings()
    if not cfg.RUNTIME_DATABASE_URL and cfg.ENVIRONMENT != "test":
        logger.warning(
            "using_fallback_database_url_for_runtime",
            environment=cfg.ENVIRONMENT,
        )
    logger.info("wayfold_api_starting")
    yield
    engine = get_engine()
    await engine.dispose()
    logger.info("wayfold_api_stopped")


def create_app(settings: Settings | None = None) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(
        log_level=cfg.LOG_LEVEL,
        json_logs=cfg.ENVIRONMENT not in ("development", "test"),
    )

    docs_url = "/docs" if cfg.docs_enabled else None
    redoc_url = "/redoc" if cfg.docs_enabled else None
    openapi_url = "/openapi.json" if cfg.docs_enabled else None

    app = FastAPI(
        title=cfg.APP_NAME,
        version=cfg.APP_VERSION,
        docs_url=docs_url,
        redoc_url=redoc_url,
        openapi_url=openapi_url,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Organization-Id", "X-Correlation-ID"],
    )

    limiter = InMemoryRateLimiter(
        max_requests=cfg.RATE_LIMIT_REQUESTS,
        window_seconds=cfg.RATE_LIMIT_WINDOW_SECONDS,
        max_clients=cfg.RATE_LIMIT_MAX_CLIENTS,
    )
    sensitive_limiter = InMemoryRateLimiter(
        max_requests=cfg.SENSITIVE_RATE_LIMIT_REQUESTS,
        window_seconds=cfg.RATE_LIMIT_WINDOW_SECONDS,
        max_clients=cfg.RATE_LIMIT_MAX_CLIENTS,
    )
    app.add_middleware(RateLimitMiddleware, limiter=limiter, sensitive_limiter=sensitive_limiter)
    app.add_middleware(RequestContextMiddleware, max_body_bytes=cfg.MAX_REQUEST_BODY_BYTES)

    register_exception_handlers(app)
    app.include_router(api_router, prefix=cfg.API_V1_PREFIX)

    return app


app = create_app()
