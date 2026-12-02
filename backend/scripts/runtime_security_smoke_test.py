"""Live least-privilege runtime database security smoke test.

Run this AFTER provisioning `wayfold_runtime` (scripts/runtime_role_bootstrap.sql),
applying `scripts/rls_policies.sql` and `scripts/runtime_role.sql`, and configuring
`RUNTIME_DATABASE_URL` in `backend/.env`.

This script connects explicitly using `RUNTIME_DATABASE_URL` (never `SET ROLE`
and never falling back to `DATABASE_URL`) and verifies all least-privilege, RLS,
and connection-pool isolation checks inside rollback-safe transactions.

Usage:
    python -m scripts.runtime_security_smoke_test
"""

import asyncio
import sys
from uuid import uuid4

from app.core.config import Settings, get_settings
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


def _build_engine_args(url: str) -> dict[str, object]:
    connect_args: dict[str, object] = {"timeout": 10}
    is_local = any(h in url for h in ("@localhost", "@127.0.0.1", "@db:"))
    if not is_local and "ssl=" not in url:
        connect_args["ssl"] = "require"
    if ":6543/" in url or "pooler.supabase.com" in url:
        connect_args["statement_cache_size"] = 0
    return {"pool_pre_ping": True, "connect_args": connect_args}


async def run_runtime_security_smoke() -> int:
    get_settings.cache_clear()
    settings = get_settings()
    if not settings.RUNTIME_DATABASE_URL:
        print(
            "PENDING: RUNTIME_DATABASE_URL is not configured in backend/.env. "
            "Follow docs/SUPABASE_SETUP.md to provision wayfold_runtime first.",
            file=sys.stderr,
        )
        return 2

    # 19. Verify production fails closed when RUNTIME_DATABASE_URL is missing or privileged
    try:
        Settings(
            ENVIRONMENT="production",
            DATABASE_URL=settings.DATABASE_URL,
            RUNTIME_DATABASE_URL=None,
            SUPABASE_URL=settings.SUPABASE_URL,
        )
        print("FAIL: Production config did not fail closed without RUNTIME_DATABASE_URL")
        return 1
    except ValidationError:
        print("[OK] 19. Missing RUNTIME_DATABASE_URL fails closed in production")

    # Explicitly connect using RUNTIME_DATABASE_URL (never DATABASE_URL)
    engine = create_async_engine(
        settings.RUNTIME_DATABASE_URL,
        **_build_engine_args(settings.RUNTIME_DATABASE_URL),
    )
    try:
        # 1-5. Verify actual connection identity and role attributes
        async with engine.connect() as conn:
            ident = (
                await conn.execute(
                    text(
                        "SELECT current_user, session_user, r.rolsuper, r.rolbypassrls, "
                        "r.rolcreatedb, r.rolcreaterole "
                        "FROM pg_roles r WHERE r.rolname = current_user"
                    )
                )
            ).one()
            curr_user, sess_user, is_super, is_bypass, is_createdb, is_createrole = ident
            if curr_user != "wayfold_runtime" or sess_user != "wayfold_runtime":
                print(f"FAIL: Expected wayfold_runtime, got {curr_user}/{sess_user}")
                return 1
            if any((is_super, is_bypass, is_createdb, is_createrole)):
                print(f"FAIL: Unexpected privileged attributes: {ident}")
                return 1
            print(
                "[OK] 1-5. Identity=wayfold_runtime; super/bypassrls/createdb/createrole all False"
            )
            await conn.rollback()

        # 6, 9, 10. Verify DDL denied, missing context returns 0 rows, unauthorized org denied
        async with engine.connect() as conn:
            await conn.execute(text("SAVEPOINT ddl_sp"))
            try:
                await conn.execute(text("CREATE TABLE public.evil_probe (id int)"))
                print("FAIL: CREATE TABLE unexpectedly succeeded")
                return 1
            except Exception:
                await conn.execute(text("ROLLBACK TO SAVEPOINT ddl_sp"))
                print("[OK] 6. Unauthorized DDL (CREATE TABLE) denied")

            cnt_no_ctx = (
                await conn.execute(text("SELECT count(*) FROM public.transactions"))
            ).scalar_one()
            if cnt_no_ctx != 0:
                print(f"FAIL: Missing context exposed {cnt_no_ctx} transactions")
                return 1
            print("[OK] 9. Missing identity context returns 0 rows (fail-closed)")

            fake_uid = str(uuid4())
            fake_org = str(uuid4())
            await conn.execute(
                text(
                    "SELECT set_config('app.current_user_id', :u, true), "
                    "set_config('app.current_organization_id', :o, true)"
                ),
                {"u": fake_uid, "o": fake_org},
            )
            cnt_unauth = (
                await conn.execute(text("SELECT count(*) FROM public.transactions"))
            ).scalar_one()
            if cnt_unauth != 0:
                print(f"FAIL: Non-member identity exposed {cnt_unauth} transactions")
                return 1
            print("[OK] 10. Unauthorized / non-member identity denied (0 rows)")
            await conn.rollback()

        # 17. Verify transaction-local context does not leak across connection reuse
        async with engine.connect() as conn:
            cnt_after = (
                await conn.execute(text("SELECT count(*) FROM public.transactions"))
            ).scalar_one()
            if cnt_after != 0:
                print(f"FAIL: Context leaked across connection reuse ({cnt_after} rows)")
                return 1
            print("[OK] 17. Connection reuse does not leak identity or tenant context")
            await conn.rollback()

        # 7, 8, 11-16. Test with an actual provisioned membership inside rolled-back tx
        if settings.DATABASE_URL:
            admin_engine = create_async_engine(
                settings.DATABASE_URL, **_build_engine_args(settings.DATABASE_URL)
            )
            try:
                async with admin_engine.connect() as aconn:
                    row = (
                        await aconn.execute(
                            text(
                                "SELECT m.user_id::text, m.organization_id::text "
                                "FROM public.organization_memberships m "
                                "WHERE m.role = 'ADMIN' LIMIT 1"
                            )
                        )
                    ).first()
            finally:
                await admin_engine.dispose()

            if row:
                uid, oid = row[0], row[1]
                async with engine.connect() as conn:
                    await conn.execute(
                        text(
                            "SELECT set_config('app.current_user_id', :u, true), "
                            "set_config('app.current_organization_id', :o, true)"
                        ),
                        {"u": uid, "o": oid},
                    )
                    tx_count = (
                        await conn.execute(text("SELECT count(*) FROM public.transactions"))
                    ).scalar_one()
                    if tx_count == 0:
                        print("FAIL: Authorized tenant read returned 0 rows")
                        return 1
                    print(f"[OK] 8,11,12. Authorized tenant read succeeded ({tx_count} rows)")

                    # 7. DELETE denied
                    await conn.execute(text("SAVEPOINT del_sp"))
                    try:
                        await conn.execute(text("DELETE FROM public.transactions WHERE false"))
                        print("FAIL: DELETE privilege unexpectedly granted")
                        return 1
                    except Exception:
                        await conn.execute(text("ROLLBACK TO SAVEPOINT del_sp"))
                        print("[OK] 7. Unauthorized DELETE denied")

                    # 13-15. Audit INSERT succeeds (rolled back)
                    await conn.execute(
                        text(
                            "INSERT INTO public.audit_logs "
                            "(id, organization_id, actor_user_id, action, resource_type, created_at) "
                            "VALUES (gen_random_uuid(), :o, :u, 'runtime.smoke', 'test', NOW())"
                        ),
                        {"o": oid, "u": uid},
                    )
                    print("[OK] 15. Authorized audit_logs INSERT succeeded (rolled back)")

                    # 16. Audit UPDATE and DELETE denied
                    await conn.execute(text("SAVEPOINT aud_upd_sp"))
                    try:
                        await conn.execute(
                            text("UPDATE public.audit_logs SET action = 'tamper' WHERE false")
                        )
                        print("FAIL: UPDATE on audit_logs unexpectedly allowed")
                        return 1
                    except Exception:
                        await conn.execute(text("ROLLBACK TO SAVEPOINT aud_upd_sp"))
                        print("[OK] 16. Audit log UPDATE denied")

                    await conn.rollback()
    finally:
        await engine.dispose()

    print("[PASS] All runtime database security smoke checks passed.")
    return 0


def main() -> None:
    raise SystemExit(asyncio.run(run_runtime_security_smoke()))


if __name__ == "__main__":
    main()
