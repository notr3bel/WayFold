from collections.abc import AsyncGenerator
from uuid import UUID

from app.core.config import Settings, get_settings
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)


def create_engine_from_settings(settings: Settings) -> AsyncEngine:
    """Create an async SQLAlchemy engine configured for the target database."""
    db_url = settings.runtime_database_url
    kwargs: dict[str, object] = {
        "echo": settings.DB_ECHO,
        "pool_pre_ping": True,
    }
    if not db_url.startswith("sqlite"):
        kwargs["pool_size"] = settings.DB_POOL_SIZE
        kwargs["max_overflow"] = settings.DB_MAX_OVERFLOW
        kwargs["pool_recycle"] = 1800
        connect_args: dict[str, object] = {"timeout": 10}
        is_local_db = any(h in db_url for h in ("@localhost", "@127.0.0.1", "@db:"))
        if not is_local_db and "ssl=" not in db_url:
            connect_args["ssl"] = "require"
        if settings.use_pgbouncer_compat:
            # Required for Supabase PgBouncer Transaction Pooler (port 6543)
            connect_args["statement_cache_size"] = 0
        kwargs["connect_args"] = connect_args

    return create_async_engine(db_url, **kwargs)


_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_engine() -> AsyncEngine:
    global _engine
    if _engine is None:
        _engine = create_engine_from_settings(get_settings())
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    global _session_factory
    if _session_factory is None:
        _session_factory = async_sessionmaker(
            bind=get_engine(),
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
        )
    return _session_factory


async def set_rls_user_context(session: AsyncSession, user_id: UUID) -> None:
    """Bind verified user_id to the current PostgreSQL transaction for membership lookup."""
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.current_user_id', :uid, true)"),
            {"uid": str(user_id)},
        )


async def set_rls_tenant_context(
    session: AsyncSession, user_id: UUID, organization_id: UUID
) -> None:
    """Bind verified user_id and authoritative organization_id to the current transaction."""
    bind = session.get_bind()
    if bind is not None and bind.dialect.name == "postgresql":
        await session.execute(
            text(
                "SELECT set_config('app.current_user_id', :uid, true), "
                "set_config('app.current_organization_id', :org_id, true)"
            ),
            {"uid": str(user_id), "org_id": str(organization_id)},
        )


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    """Request-scoped async database session dependency."""
    factory = get_session_factory()
    async with factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
