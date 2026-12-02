-- ==============================================================================
-- Wayfold Supabase Row Level Security (RLS), Grants & Runtime Context Policies
-- Run this in the Supabase SQL Editor AFTER running `alembic upgrade head`.
--
-- Supports BOTH:
--   1. Supabase PostgREST `authenticated` role (via auth.uid())
--   2. Dedicated FastAPI `wayfold_runtime` role (via transaction-local GUCs
--      `app.current_user_id` and `app.current_organization_id` set after JWT
--      verification and authoritative membership resolution).
--
-- Fail-closed behavior:
--   If transaction-local GUCs are unset, malformed, or unauthorized, helper
--   functions return NULL / empty set, yielding 0 rows for `wayfold_runtime`.
-- ==============================================================================

BEGIN;

-- 1. Link profiles.id to auth.users(id) on Supabase
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM pg_constraint WHERE conname = 'fk_profiles_auth_users'
    ) THEN
        ALTER TABLE public.profiles
            ADD CONSTRAINT fk_profiles_auth_users
            FOREIGN KEY (id) REFERENCES auth.users(id) ON DELETE CASCADE;
    END IF;
END $$;

-- 2. Safe GUC helper functions (never raise on invalid/empty GUCs; fail closed to NULL)
CREATE OR REPLACE FUNCTION public.effective_user_id()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path = public, pg_temp
AS $$
DECLARE
    raw_val text;
BEGIN
    raw_val := NULLIF(current_setting('app.current_user_id', true), '');
    IF raw_val IS NULL THEN
        RETURN auth.uid();
    END IF;
    RETURN raw_val::uuid;
EXCEPTION WHEN invalid_text_representation THEN
    RETURN NULL;
END;
$$;

CREATE OR REPLACE FUNCTION public.effective_organization_id()
RETURNS uuid
LANGUAGE plpgsql
STABLE
SECURITY INVOKER
SET search_path = public, pg_temp
AS $$
DECLARE
    raw_val text;
BEGIN
    raw_val := NULLIF(current_setting('app.current_organization_id', true), '');
    IF raw_val IS NULL THEN
        RETURN NULL;
    END IF;
    RETURN raw_val::uuid;
EXCEPTION WHEN invalid_text_representation THEN
    RETURN NULL;
END;
$$;

-- 3. Membership & RBAC SECURITY DEFINER helpers (restricted search_path)
CREATE OR REPLACE FUNCTION public.user_organization_ids()
RETURNS SETOF uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT organization_id
    FROM public.organization_memberships
    WHERE user_id = auth.uid();
$$;

REVOKE ALL ON FUNCTION public.user_organization_ids() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.user_organization_ids() TO authenticated;

CREATE OR REPLACE FUNCTION public.effective_user_organization_ids()
RETURNS SETOF uuid
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT organization_id
    FROM public.organization_memberships
    WHERE user_id = public.effective_user_id();
$$;

REVOKE ALL ON FUNCTION public.effective_user_organization_ids() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.effective_user_organization_ids() TO authenticated;

CREATE OR REPLACE FUNCTION public.has_org_role(target_org_id uuid, allowed_roles text[])
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.organization_memberships
        WHERE organization_id = target_org_id
          AND user_id = auth.uid()
          AND role = ANY(allowed_roles)
    );
$$;

REVOKE ALL ON FUNCTION public.has_org_role(uuid, text[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.has_org_role(uuid, text[]) TO authenticated;

CREATE OR REPLACE FUNCTION public.effective_has_org_role(target_org_id uuid, allowed_roles text[])
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.organization_memberships
        WHERE organization_id = target_org_id
          AND user_id = public.effective_user_id()
          AND role = ANY(allowed_roles)
    );
$$;

REVOKE ALL ON FUNCTION public.effective_has_org_role(uuid, text[]) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.effective_has_org_role(uuid, text[]) TO authenticated;

REVOKE ALL ON FUNCTION public.effective_user_id() FROM PUBLIC;
REVOKE ALL ON FUNCTION public.effective_organization_id() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.effective_user_id() TO authenticated;
GRANT EXECUTE ON FUNCTION public.effective_organization_id() TO authenticated;

-- If wayfold_runtime role already exists, refresh its execute grants
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'wayfold_runtime') THEN
        GRANT EXECUTE ON FUNCTION
            public.effective_user_id(),
            public.effective_organization_id(),
            public.effective_user_organization_ids(),
            public.effective_has_org_role(uuid, text[])
        TO wayfold_runtime;
    END IF;
END $$;

-- 4. Enable RLS on all application tables + alembic_version
ALTER TABLE public.alembic_version ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.organization_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.customers ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.products ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transactions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transaction_items ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.transaction_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.workflow_steps ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;

-- 5. Least-privilege table grants for Supabase anon & authenticated
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon;
REVOKE ALL ON public.alembic_version FROM anon, authenticated;

REVOKE INSERT, UPDATE, DELETE, TRUNCATE ON
    public.organizations,
    public.profiles,
    public.organization_memberships,
    public.customers,
    public.products,
    public.transactions,
    public.transaction_items,
    public.transaction_events,
    public.workflow_runs,
    public.workflow_steps,
    public.audit_logs
FROM authenticated;

REVOKE UPDATE, DELETE, TRUNCATE ON public.reports FROM authenticated;

GRANT SELECT ON
    public.organizations,
    public.profiles,
    public.organization_memberships,
    public.customers,
    public.products,
    public.transactions,
    public.transaction_items,
    public.transaction_events,
    public.workflow_runs,
    public.workflow_steps,
    public.audit_logs
TO authenticated;

GRANT SELECT, INSERT ON public.reports TO authenticated;

-- 6. Policies for Supabase `authenticated` (PostgREST)
DROP POLICY IF EXISTS "Users can view own profile" ON public.profiles;
CREATE POLICY "Users can view own profile"
    ON public.profiles FOR SELECT
    TO authenticated
    USING (id = auth.uid());

DROP POLICY IF EXISTS "Users can view their organizations" ON public.organizations;
CREATE POLICY "Users can view their organizations"
    ON public.organizations FOR SELECT
    TO authenticated
    USING (id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Users can view memberships in their organizations" ON public.organization_memberships;
CREATE POLICY "Users can view memberships in their organizations"
    ON public.organization_memberships FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Tenant read for customers" ON public.customers;
CREATE POLICY "Tenant read for customers"
    ON public.customers FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Tenant read for products" ON public.products;
CREATE POLICY "Tenant read for products"
    ON public.products FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Tenant read for transactions" ON public.transactions;
CREATE POLICY "Tenant read for transactions"
    ON public.transactions FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Tenant read for transaction_items" ON public.transaction_items;
CREATE POLICY "Tenant read for transaction_items"
    ON public.transaction_items FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Tenant read for transaction_events" ON public.transaction_events;
CREATE POLICY "Tenant read for transaction_events"
    ON public.transaction_events FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Tenant read for reports" ON public.reports;
CREATE POLICY "Tenant read for reports"
    ON public.reports FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Authorized roles can create reports" ON public.reports;
CREATE POLICY "Authorized roles can create reports"
    ON public.reports FOR INSERT
    TO authenticated
    WITH CHECK (public.has_org_role(organization_id, ARRAY['ADMIN', 'OPERATOR', 'ANALYST']));

DROP POLICY IF EXISTS "Tenant read for workflow_runs" ON public.workflow_runs;
CREATE POLICY "Tenant read for workflow_runs"
    ON public.workflow_runs FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Tenant read for workflow_steps" ON public.workflow_steps;
CREATE POLICY "Tenant read for workflow_steps"
    ON public.workflow_steps FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

DROP POLICY IF EXISTS "Tenant read for audit_logs" ON public.audit_logs;
CREATE POLICY "Tenant read for audit_logs"
    ON public.audit_logs FOR SELECT
    TO authenticated
    USING (organization_id IN (SELECT public.user_organization_ids()));

-- 7. Policies for `wayfold_runtime` (applied when role exists)
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'wayfold_runtime') THEN
        -- Identity & membership resolution (scoped strictly to effective_user_id())
        EXECUTE 'DROP POLICY IF EXISTS "Runtime read own profile" ON public.profiles';
        EXECUTE 'CREATE POLICY "Runtime read own profile" ON public.profiles FOR SELECT TO wayfold_runtime USING (id = public.effective_user_id())';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime read own memberships" ON public.organization_memberships';
        EXECUTE 'CREATE POLICY "Runtime read own memberships" ON public.organization_memberships FOR SELECT TO wayfold_runtime USING (user_id = public.effective_user_id())';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime read own organizations" ON public.organizations';
        EXECUTE 'CREATE POLICY "Runtime read own organizations" ON public.organizations FOR SELECT TO wayfold_runtime USING (id IN (SELECT public.effective_user_organization_ids()))';

        -- Tenant-scoped business data (requires BOTH effective_organization_id AND verified membership)
        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read customers" ON public.customers';
        EXECUTE 'CREATE POLICY "Runtime tenant read customers" ON public.customers FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read products" ON public.products';
        EXECUTE 'CREATE POLICY "Runtime tenant read products" ON public.products FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read transactions" ON public.transactions';
        EXECUTE 'CREATE POLICY "Runtime tenant read transactions" ON public.transactions FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read transaction_items" ON public.transaction_items';
        EXECUTE 'CREATE POLICY "Runtime tenant read transaction_items" ON public.transaction_items FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read transaction_events" ON public.transaction_events';
        EXECUTE 'CREATE POLICY "Runtime tenant read transaction_events" ON public.transaction_events FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        -- Reports (read + role-gated insert)
        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read reports" ON public.reports';
        EXECUTE 'CREATE POLICY "Runtime tenant read reports" ON public.reports FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime authorized insert reports" ON public.reports';
        EXECUTE 'CREATE POLICY "Runtime authorized insert reports" ON public.reports FOR INSERT TO wayfold_runtime WITH CHECK (organization_id = public.effective_organization_id() AND public.effective_has_org_role(organization_id, ARRAY[''ADMIN'', ''OPERATOR'', ''ANALYST'']))';

        -- Workflow runs & steps (read + insert + controlled cancel update)
        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read workflow_runs" ON public.workflow_runs';
        EXECUTE 'CREATE POLICY "Runtime tenant read workflow_runs" ON public.workflow_runs FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant insert workflow_runs" ON public.workflow_runs';
        EXECUTE 'CREATE POLICY "Runtime tenant insert workflow_runs" ON public.workflow_runs FOR INSERT TO wayfold_runtime WITH CHECK (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant update workflow_runs" ON public.workflow_runs';
        EXECUTE 'CREATE POLICY "Runtime tenant update workflow_runs" ON public.workflow_runs FOR UPDATE TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids())) WITH CHECK (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read workflow_steps" ON public.workflow_steps';
        EXECUTE 'CREATE POLICY "Runtime tenant read workflow_steps" ON public.workflow_steps FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant insert workflow_steps" ON public.workflow_steps';
        EXECUTE 'CREATE POLICY "Runtime tenant insert workflow_steps" ON public.workflow_steps FOR INSERT TO wayfold_runtime WITH CHECK (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant update workflow_steps" ON public.workflow_steps';
        EXECUTE 'CREATE POLICY "Runtime tenant update workflow_steps" ON public.workflow_steps FOR UPDATE TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids())) WITH CHECK (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        -- Audit logs (read + insert only; UPDATE/DELETE denied at table grant level)
        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant read audit_logs" ON public.audit_logs';
        EXECUTE 'CREATE POLICY "Runtime tenant read audit_logs" ON public.audit_logs FOR SELECT TO wayfold_runtime USING (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';

        EXECUTE 'DROP POLICY IF EXISTS "Runtime tenant insert audit_logs" ON public.audit_logs';
        EXECUTE 'CREATE POLICY "Runtime tenant insert audit_logs" ON public.audit_logs FOR INSERT TO wayfold_runtime WITH CHECK (organization_id = public.effective_organization_id() AND organization_id IN (SELECT public.effective_user_organization_ids()))';
    END IF;
END $$;

COMMIT;
