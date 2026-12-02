# Supabase Setup & Demonstration Account Guide

Follow these 16 steps in order to connect Wayfold to a real Supabase project. Use placeholder values only in documentation and never paste real secrets into chat or commit `.env` files.

---

## 1. Create a Dedicated Supabase Project
Create a new project in the [Supabase Dashboard](https://supabase.com/dashboard) and wait for PostgreSQL provisioning to finish.

## 2. Locate the Project URL
In **Project Settings → API** (or **Data API**), copy the **Project URL**:
`https://<your-project-ref>.supabase.co`

## 3. Locate the Publishable or Legacy Anon Key
In **Project Settings → API**, copy the **anon / publishable** key (never use the `service_role` secret key in the frontend).

## 4. Identify the Configured JWT Signing Mechanism
In **Project Settings → API → JWT Settings**:
- **Asymmetric JWKS (Recommended)**: Modern Supabase projects sign user JWTs with **ES256** or **RS256** keys published at `https://<your-project-ref>.supabase.co/auth/v1/.well-known/jwks.json`. Keep `SUPABASE_JWT_ALLOWED_ALGORITHMS=["ES256","RS256"]`.
- **Legacy HS256**: Only if your project uses legacy symmetric HS256 signing, copy the **JWT Secret** and configure `SUPABASE_JWT_ALLOWED_ALGORITHMS=["HS256"]` with `SUPABASE_JWT_SECRET`.

## 5. Select a Compatible PostgreSQL Connection String
In **Project Settings → Database → Connect**, copy the PostgreSQL URI and replace the scheme with `postgresql+asyncpg://`:
- **Direct Connection (port `5432`)** or **Session Pooler (port `5432`)**: Recommended for Alembic migrations (`alembic upgrade head`) and long-lived connections:
  `postgresql+asyncpg://postgres:<DB_PASSWORD>@db.<your-project-ref>.supabase.co:5432/postgres`
- **Transaction Pooler (PgBouncer, port `6543`)**: Suitable for high-concurrency stateless API queries:
  `postgresql+asyncpg://postgres.<your-project-ref>:<DB_PASSWORD>@aws-0-<region>.pooler.supabase.com:6543/postgres`
  - **Pooler Limitation**: PgBouncer in Transaction mode does not support `asyncpg` prepared statement caching or session-level `SET` commands. Wayfold automatically sets `statement_cache_size=0` when it detects port `6543` or `pooler.supabase.com` (or when `DB_DISABLE_PREPARED_STATEMENTS=true`). Always run `alembic upgrade head` over a Direct or Session-mode (`5432`) connection.

## 6. Configure `backend/.env`
Copy `backend/.env.example` to `backend/.env` and populate:
```env
ENVIRONMENT=development
DATABASE_URL=postgresql+asyncpg://postgres:<DB_PASSWORD>@db.<your-project-ref>.supabase.co:5432/postgres
SUPABASE_URL=https://<your-project-ref>.supabase.co
SUPABASE_JWT_ALLOWED_ALGORITHMS=["ES256","RS256"]
SUPABASE_JWKS_URL=https://<your-project-ref>.supabase.co/auth/v1/.well-known/jwks.json
SUPABASE_JWT_AUDIENCE=authenticated
CORS_ORIGINS=["http://localhost:3000"]
```

## 7. Configure `frontend/.env.local`
Copy `frontend/.env.example` to `frontend/.env.local` and populate:
```env
NEXT_PUBLIC_SUPABASE_URL=https://<your-project-ref>.supabase.co
NEXT_PUBLIC_SUPABASE_ANON_KEY=<your-supabase-anon-or-publishable-key>
NEXT_PUBLIC_API_URL=http://localhost:8000
```

## 8. Run Alembic Migrations
```bash
cd backend
.\.venv\Scripts\activate   # or: source .venv/bin/activate
alembic upgrade head
```

## 9. Apply RLS Policies & Least-Privilege Grants
Open the **Supabase SQL Editor** and execute the entire contents of `backend/scripts/rls_policies.sql`. This script is idempotent and:
- Links `public.profiles(id)` to `auth.users(id)`.
- Enables RLS on all 12 tables.
- Revokes `INSERT`, `UPDATE`, `DELETE`, `TRUNCATE` on `public.audit_logs` from `anon` and `authenticated`.

## 10. Seed Demonstration Data
```bash
cd backend
python -m scripts.seed
```
This idempotently seeds the `spectov-ops` organization, 500 customers, 60 products, and 5,000 transactions (including the `PayPulse Gateway` timeout incident).

## 11. Create Demonstration Authentication Users
In **Supabase Dashboard → Authentication → Users → Add user → Create new user**:
- Create `admin@spectov.test` (and optionally `viewer@spectov.test`, `analyst@spectov.test`) with **Auto Confirm User** enabled.
- Disable **Allow new users to sign up** in **Authentication → Providers → Email** if you want public registration disabled at the Supabase level as well.

## 12. Link Authentication Users to `profiles`
Copy each created user's UUID from `auth.users` and run in the **Supabase SQL Editor**:
```sql
INSERT INTO public.profiles (id, email, full_name, created_at, updated_at)
VALUES (
  '<SUPABASE_AUTH_USER_UUID>',
  'admin@spectov.test',
  'SpectoV Admin',
  NOW(),
  NOW()
)
ON CONFLICT (id) DO UPDATE SET email = EXCLUDED.email, updated_at = NOW();
```

## 13. Create Organization Memberships & 14. Assign Demonstration Roles
In the **Supabase SQL Editor**, assign each user's role (`ADMIN`, `OPERATOR`, `ANALYST`, or `VIEWER`) in `spectov-ops`:
```sql
INSERT INTO public.organization_memberships (id, organization_id, user_id, role, created_at, updated_at)
SELECT
  gen_random_uuid(),
  o.id,
  '<SUPABASE_AUTH_USER_UUID>',
  'ADMIN',
  NOW(),
  NOW()
FROM public.organizations o
WHERE o.slug = 'spectov-ops'
ON CONFLICT (organization_id, user_id) DO UPDATE SET role = EXCLUDED.role, updated_at = NOW();
```

## 15. Start the Backend and Frontend
```bash
# Terminal 1 (Backend)
cd backend
uvicorn app.main:app --reload --port 8000

# Terminal 2 (Frontend)
cd frontend
npm run dev
```

## 16. Run Authentication and Database Smoke Tests
1. Run the PostgreSQL integration smoke script:
   ```bash
   cd backend
   python -m scripts.pg_smoke_test
   ```
2. Verify `/api/v1/health` returns `{"status":"ok","database":"ok"}`.
3. Open `http://localhost:3000/login`, sign in with `admin@spectov.test`, and verify the Overview dashboard, Transactions, Customers, Products, and Reports load live PostgreSQL data.
