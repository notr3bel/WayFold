-- ==============================================================================
-- Step 1 of 3: Bootstrap Least-Privilege Runtime Role (`wayfold_runtime`)
--
-- Execute this FIRST in the Supabase SQL Editor after replacing
-- '<CHOOSE_STRONG_RUNTIME_PASSWORD>' with a strong locally generated password.
--
-- Uses Supabase-compatible role creation (relying on safe PostgreSQL defaults
-- for non-superuser creators: NOSUPERUSER, NOCREATEDB, NOCREATEROLE,
-- NOBYPASSRLS, NOREPLICATION) and verifies all 7 attributes without requiring
-- superuser-only ALTER ROLE operations.
--
-- Safe to re-run: never alters or resets an existing password.
-- ==============================================================================

BEGIN;

DO $$
DECLARE
    v_role record;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'wayfold_runtime') THEN
        CREATE ROLE wayfold_runtime
            WITH LOGIN
            PASSWORD '<CHOOSE_STRONG_RUNTIME_PASSWORD>'
            NOINHERIT;
    END IF;

    SELECT
        rolcanlogin,
        rolsuper,
        rolcreatedb,
        rolcreaterole,
        rolinherit,
        rolbypassrls,
        rolreplication
    INTO v_role
    FROM pg_roles
    WHERE rolname = 'wayfold_runtime';

    IF NOT v_role.rolcanlogin
       OR v_role.rolsuper
       OR v_role.rolcreatedb
       OR v_role.rolcreaterole
       OR v_role.rolinherit
       OR v_role.rolbypassrls
       OR v_role.rolreplication THEN
        RAISE EXCEPTION 'wayfold_runtime does not meet least-privilege attribute requirements: %', v_role;
    END IF;
END $$;

COMMIT;
