-- ==============================================================================
-- Step 3 of 3: Apply Least-Privilege Runtime Grants to `wayfold_runtime`
--
-- Execute this AFTER:
--   1. backend/scripts/runtime_role_bootstrap.sql
--   2. backend/scripts/rls_policies.sql
--
-- Safe to re-run: verifies role attributes and applies idempotent
-- table/column/function grants without altering passwords.
-- ==============================================================================

BEGIN;

DO $$
DECLARE
    v_role record;
BEGIN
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

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Role wayfold_runtime does not exist. Run runtime_role_bootstrap.sql first.';
    END IF;

    IF NOT v_role.rolcanlogin
       OR v_role.rolsuper
       OR v_role.rolcreatedb
       OR v_role.rolcreaterole
       OR v_role.rolinherit
       OR v_role.rolbypassrls
       OR v_role.rolreplication THEN
        RAISE EXCEPTION 'wayfold_runtime has unexpected privileges: %', v_role;
    END IF;
END $$;

REVOKE ALL ON SCHEMA public FROM wayfold_runtime;
GRANT USAGE ON SCHEMA public TO wayfold_runtime;

REVOKE ALL ON ALL TABLES IN SCHEMA public FROM wayfold_runtime;
REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM wayfold_runtime;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA public FROM wayfold_runtime;

-- Read access to Milestone 1 & 2 application tables (never alembic_version or auth.*)
GRANT SELECT ON
    public.organizations,
    public.profiles,
    public.organization_memberships,
    public.customers,
    public.products,
    public.transactions,
    public.transaction_items,
    public.transaction_events,
    public.reports,
    public.workflow_runs,
    public.workflow_steps,
    public.audit_logs
TO wayfold_runtime;

-- Minimal write access for Milestone 1 & 2 operations
GRANT INSERT ON
    public.reports,
    public.workflow_runs,
    public.workflow_steps,
    public.audit_logs
TO wayfold_runtime;

GRANT UPDATE (
    status,
    execution_attempt_id,
    idempotency_key,
    started_at,
    completed_at,
    execution_duration_ms,
    error_code,
    error_message,
    verification_status,
    result_summary,
    results_json,
    approved_by,
    approved_at,
    approval_status,
    approval_note,
    execution_owner,
    execution_generation,
    lease_expires_at,
    last_heartbeat_at,
    recovery_metadata_json,
    observability_json,
    updated_at
) ON public.workflow_runs TO wayfold_runtime;

GRANT UPDATE (
    status,
    output_json,
    started_at,
    completed_at,
    duration_ms,
    verification_status,
    verification_notes_json,
    error_code,
    error_message,
    attempt_count,
    params_digest,
    recovery_metadata_json,
    updated_at
) ON public.workflow_steps TO wayfold_runtime;

-- Helper functions required by RLS policies
GRANT EXECUTE ON FUNCTION
    public.effective_user_id(),
    public.effective_organization_id(),
    public.effective_user_organization_ids(),
    public.effective_has_org_role(uuid, text[])
TO wayfold_runtime;

COMMIT;
