# PranaRoute deployment guide

PranaRoute is an isolated synthetic demonstration. Complete the local P0 acceptance criteria and independent review before requesting release approval. Hosted setup remains gated by owner approval. [P0 acceptance criteria](../04-quality/ACCEPTANCE_CRITERIA.md)

## Local Docker Compose

Run from the repository root with Docker Compose v2. For a fresh setup only, copy `.env.example` to `.env`. Default ports are bound to loopback. The backend image includes the checked-in `data/` fixtures.

```sh
docker compose config --quiet
docker compose up -d --wait db
docker compose build backend web
docker compose run --rm backend python -m alembic upgrade head
docker compose run --rm backend python -m app.cli.seed
docker compose up -d --wait backend web
curl --fail --silent http://localhost:8000/health
```

Open `http://localhost:5173`. Vite proxies HTTP and WebSocket requests to FastAPI. PostgreSQL listens on `localhost:5433` for host tools. To run this stack alongside another copy, choose new `PRANAROUTE_DB_PORT`, `PRANAROUTE_API_PORT`, and `PRANAROUTE_WEB_PORT` values and use a separate Compose project name. Redis is optional. When exercising the Redis service, enable the `optional` profile and set `REDIS_URL=redis://redis:6379/0`.

Migrate once before starting the application. The seed uses the checked-in synthetic fixture and fills missing rows and facility assignments. Re-running it preserves existing capacity counts and observations. To reproduce an initial scenario, use a fresh isolated database. `docker compose down` retains the database volume.

## Verification

Use a dedicated disposable local PostgreSQL database for Pytest. The test harness resets its schema. Use a different fresh seeded database for the browser suite. The CI Browser Acceptance job applies Alembic, seeds its own PostgreSQL service, starts the real FastAPI app with Redis unset, and runs Chromium against the frontend. On failure it uploads the Playwright report, trace and screenshot outputs, and API logs from the ephemeral runner.

```sh
python deploy/check_config.py
```

Run this check from the repository root in the backend environment. It checks provider configuration, the SPA routes, and the hold policy. Health checks only report service startup. Use the full P0 evidence for workflow and integrity claims.

## Hosted setup after release approval

### Supabase PostgreSQL in Mumbai

Use the existing dedicated synthetic project and its **Session pooler** connection on port `5432`. Copy the username and host from the project Connect dialog, and URL-encode the password. Use TLS with the appropriate parameter for each driver. Disable the Supabase Data API for the dedicated demo project so application tables remain behind FastAPI authorization. [Supabase connection modes](https://supabase.com/docs/guides/database/connecting-to-postgres) · [Supabase Data API controls](https://supabase.com/docs/guides/api/securing-your-api)

```dotenv
DATABASE_URL=postgresql+asyncpg://USER:PASSWORD@HOST:5432/postgres?ssl=require
ALEMBIC_DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/postgres?sslmode=require
```

Set the runtime connection as a Render secret. Supply the synchronous URL in the authorized release operator's environment for migrations. After confirming the project and target database, run `python -m alembic upgrade head` and `python -m alembic current` from `backend/`. Seed the designated synthetic database with `APP_ENV=staging`, `DEMO_MODE=true`, the runtime URL, and operator-configured private credentials (`DEMO_USER_PASSWORD` / `DEMO_USER_PASSWORDS`). Hosted databases are outside the Pytest and Playwright environments.

### Render Free in Singapore

Use `deploy/render.yaml` for the existing web service. Set the service root to the repository root, and keep Python 3.12, `/health`, and one Uvicorn worker. The build installs `backend/requirements.txt`. The start command enters `backend/`, so `data/` remains at the repository root for fixtures. Run migrations from the operator environment before starting the release. Render's pre-deploy command is a paid instance option. [Render Blueprint reference](https://render.com/docs/blueprint-spec) · [Render Python version](https://render.com/docs/python-version)

Set `DATABASE_URL` (async URL), `SECRET_KEY`, `ALLOWED_ORIGINS` using the verified Vercel HTTPS origin, `APP_ENV=staging`, `APP_DEBUG=false`, `DEMO_MODE=true`, `SESSION_COOKIE_NAME=pranaroute_session`, `SESSION_MAX_AGE_SECONDS=1800`, `ROUTING_PROVIDER=fixture`, policy timers (`REQUEST_TIMEOUT_SECONDS=60`, `HOLD_INITIAL_MIN_SECONDS=1200`, `HOLD_ETA_BUFFER_SECONDS=600`, `HOLD_MAX_SECONDS=3600`), trusted proxy extraction (`TRUST_PROXY_HEADERS=true`, `TRUSTED_PROXY_CIDRS=...`), and public demo bounds (`PUBLIC_DEMO_AUTH_ENABLED=false` initially until explicitly enabled, `PUBLIC_DEMO_WORKSPACE_TTL_SECONDS=7200`, `PUBLIC_DEMO_SESSION_MAX_AGE_SECONDS=1800`, `PUBLIC_DEMO_MAX_ACTIVE_WORKSPACES=50`, `PUBLIC_DEMO_MAX_USERS_PER_WORKSPACE=20`, `PUBLIC_DEMO_MAX_INCIDENTS_PER_WORKSPACE=25`, `PUBLIC_DEMO_CREATE_RATE_LIMIT=10`, `PUBLIC_DEMO_JOIN_RATE_LIMIT=20`, `PUBLIC_DEMO_RATE_WINDOW_SECONDS=600`, `PUBLIC_DEMO_MUTATION_RATE_LIMIT=60`, `PUBLIC_DEMO_WORKSPACE_MUTATION_RATE_LIMIT=120`, `PUBLIC_DEMO_MUTATION_WINDOW_SECONDS=60`). Redis can remain unset. Client IP rate-limiting evaluates `X-Forwarded-For` right-to-left only when the immediate peer is inside `TRUSTED_PROXY_CIDRS` (`0.0.0.0/0` is rejected), stopping at the rightmost untrusted proxy/caller IP so direct Render requests cannot spoof forwarded headers and Vercel proxy traffic shares only verified hops. Public self-service sessions are issued exclusively for Crew, Hospital, and Dispatcher roles in isolated ephemeral workspaces (never Admin), enforce transactional PostgreSQL workspace and per-workspace incident caps, expire cleanly, and purge bottom-up without affecting private accounts. Apply migration `a4f9c2d1e8b3` (`python -m alembic upgrade head`) before enabling public demo access. Do not place `DEMO_USER_PASSWORD` on the web runtime or in `VITE_*` variables; seed credentials belong only in the one-off operator shell. Verify Auto-Deploy is Off in the existing service's dashboard. The Blueprint also disables automatic deploys.

### Hosted Credential Initialization and Safe Seeding

Under `APP_ENV=demo` or `APP_ENV=test` (isolated local Compose, host dev, and CI), `python -m app.cli.seed` preserves deterministic local credentials (`demo123`) when `DEMO_USER_PASSWORD` is unset.

Under `APP_ENV=staging` or `APP_ENV=production` (hosted), `python -m app.cli.seed` rejects missing credentials, blank strings, passwords shorter than 12 characters, and the fixed local password `demo123`.

| Variable | Required in `staging` | Purpose |
|---|---|---|
| `APP_ENV` | Yes (`staging`) | Enables hosted Secure cookies and enforces private seed credentials |
| `DEMO_MODE` | Yes (`true`) | Gates synthetic demo seeding and keeps UI demo banner active |
| `ALEMBIC_DATABASE_URL` | Migration shell | Synchronous pooler URL (`postgresql+psycopg://...?sslmode=require`) |
| `DATABASE_URL` | Operator + Render | Async pooler URL (`postgresql+asyncpg://...?ssl=require`) |
| `SECRET_KEY` | Render | JWT/session HMAC signing key (generated, never in Git) |
| `ALLOWED_ORIGINS` | Render | Exact verified Vercel HTTPS origin (comma-separated, no trailing slash) |
| `DEMO_USER_PASSWORD` | Seed shell | Shared private passphrase (`>= 12` chars) for synthetic accounts (`crew1`, `crew2`, `dispatch1`, `admin`, `hospital1`–`hospital8`) |
| `DEMO_USER_PASSWORDS` | Optional | JSON object overriding individual logins (`'{"admin":"..."}'`) |
| `DEMO_USER_ROTATE_PASSWORDS` | Optional (`false`) | Set `true` (or pass `--rotate-passwords`) only when rotating existing non-default passwords |
| `PUBLIC_DEMO_AUTH_ENABLED` | Optional (`false` in hosted envs) | Disabled by default in `staging`/`production`; set `true` deliberately after migration and verification |
| `PUBLIC_DEMO_WORKSPACE_TTL_SECONDS` | Optional (`7200`) | Public workspace lifetime before expiry and bottom-up cleanup |
| `PUBLIC_DEMO_SESSION_MAX_AGE_SECONDS` | Optional (`1800`) | Cookie/JWT max lifetime for public demo participant sessions |
| `PUBLIC_DEMO_MAX_ACTIVE_WORKSPACES` | Optional (`50`) | Active ephemeral workspace cap synchronized with a PostgreSQL transaction advisory lock |
| `PUBLIC_DEMO_MAX_USERS_PER_WORKSPACE` | Optional (`20`) | Maximum ephemeral participants per shared public demo workspace |
| `PUBLIC_DEMO_MAX_INCIDENTS_PER_WORKSPACE` | Optional (`25`) | Maximum incidents per public workspace synchronized per workspace row lock |
| `PUBLIC_DEMO_CREATE_RATE_LIMIT` / `PUBLIC_DEMO_JOIN_RATE_LIMIT` / `PUBLIC_DEMO_RATE_WINDOW_SECONDS` | Optional (`10` / `20` / `600`) | Per-client sliding-window limits for workspace creation and shared join attempts |
| `PUBLIC_DEMO_MUTATION_RATE_LIMIT` / `PUBLIC_DEMO_WORKSPACE_MUTATION_RATE_LIMIT` / `PUBLIC_DEMO_MUTATION_WINDOW_SECONDS` | Optional (`60` / `120` / `60`) | Per-client and per-workspace sliding-window budgets for authenticated public demo mutations |
| `TRUST_PROXY_HEADERS` / `TRUSTED_PROXY_CIDRS` | Render (`true`) | Enables right-to-left `X-Forwarded-For` parsing strictly across trusted proxy CIDRs |

Run from `backend/` in the authorized operator shell after verifying the target database:

```sh
cd backend
export APP_ENV=staging
export DEMO_MODE=true
export ALEMBIC_DATABASE_URL="postgresql+psycopg://USER:PASSWORD@HOST:5432/postgres?sslmode=require"
export DATABASE_URL="postgresql+asyncpg://USER:PASSWORD@HOST:5432/postgres?ssl=require"
python -m alembic upgrade head
python -m alembic current

read -r -s DEMO_USER_PASSWORD; export DEMO_USER_PASSWORD; echo
python -m app.cli.seed
unset DEMO_USER_PASSWORD DEMO_USER_PASSWORDS
```

Repeated seed behavior is safe and deterministic:

- **Fresh or repeated run with matching passwords**: creates missing synthetic users/facilities/observations, keeps existing capacities and source timestamps intact, and leaves unchanged passwords untouched.
- **Pre-existing `"demo123"` accounts in hosted environments**: automatically replaced with the configured private hash when `APP_ENV=staging` or `production`.
- **Pre-existing accounts with a different private password**: preserved safely without overwriting unless `--rotate-passwords` (or `DEMO_USER_ROTATE_PASSWORDS=true`) is explicitly provided.
- **Role, facility, or crew mismatches**: aborts the transaction atomically without writing partial changes.

To rotate existing private hosted demo passwords deliberately:

```sh
read -r -s DEMO_USER_PASSWORD; export DEMO_USER_PASSWORD; echo
python -m app.cli.seed --rotate-passwords
unset DEMO_USER_PASSWORD DEMO_USER_PASSWORDS
```

### Vercel Hobby

Use root directory `apps/web`, framework Vite, `npm ci`, `npm run build`, and output `dist`. Set `PRANAROUTE_RENDER_ORIGIN` in project settings to the verified Render HTTPS origin without a trailing slash. `apps/web/vercel.json` binds that setting to the HTTP API proxy and rewrites role deep links to the SPA. Vite flags are defined in that config (`VITE_API_BASE_URL=/api/v1`, `VITE_FIXTURE_PREVIEW=false`, `VITE_SHOW_MODE_TOGGLE=false`, `VITE_DEMO_MODE=true`, `VITE_DISABLE_WEBSOCKET=true`) and listed in `deploy/.env.example.frontend`. Production builds do not bundle local `demo123` quick-login shortcuts. Keep signing secrets, database credentials, and private keys in backend or operator settings. [Vercel project configuration](https://vercel.com/docs/project-configuration/vercel-json#in-route-destinations)

The browser uses same-origin HttpOnly session cookies and a CSRF header for writes. HTTP snapshots and polling supply hosted incident updates. Local Vite and Compose use real WebSocket subscriptions as well as polling. Git-triggered deployments are disabled in `vercel.json`. [Vercel Git configuration](https://vercel.com/docs/project-configuration/git-configuration#turning-off-all-automatic-deployments)

### Safe forward rollout and rollback sequence

**Forward rollout (Supabase → Render → Vercel):**
1. Keep `PUBLIC_DEMO_AUTH_ENABLED=false` (default in `deploy/render.yaml` and under `APP_ENV=staging`/`production`).
2. From the authorized operator shell using `ALEMBIC_DATABASE_URL`, run `python -m alembic upgrade head` and verify `python -m alembic current` shows `a4f9c2d1e8b3 (head)`.
3. Deploy the backend commit on Render with `TRUST_PROXY_HEADERS=true` and `TRUSTED_PROXY_CIDRS` configured; confirm `/health` passes and `GET /api/v1/auth/demo/options` reports `"enabled": false`.
4. Deploy the frontend commit on Vercel; verify private login remains functional and public demo stays gated until enabled.
5. Set `PUBLIC_DEMO_AUTH_ENABLED=true` explicitly in Render, redeploy/restart the backend, and run public workspace smoke checks.

**Rollback safety (never downgrade with live public workspace rows):**
- Old application revisions (e.g. `258cc8ed`) do not filter queries by `workspace_id IS NULL` and `app.cli.seed` on `258cc8ed` expects single-tenant unique constraints. Rolling back code while public workspace records exist would allow old revisions to read/display public incidents/facilities, and `alembic downgrade a4f9c2d1e8b3` intentionally aborts if any `demo_workspaces` or public `users`/`crews`/`facilities`/`incidents` rows exist.
- Required safe rollback sequence:
  1. Set `PUBLIC_DEMO_AUTH_ENABLED=false` on Render immediately to block new sessions and invalidate active public demo cookies on the current revision.
  2. From `backend/` with operator DB credentials, purge all active and expired public demo data:
     ```sh
     python -m app.cli.purge_public_workspaces --all --confirm
     python -m app.cli.purge_public_workspaces --check --assert-clean
     ```
  3. Only after `--assert-clean` exits `0` (confirming zero public workspace rows remain so old revisions cannot access public records), run `python -m alembic downgrade 38a538615891` and roll Render/Vercel back to the prior verified revision (`258cc8ed`).

### Hosted smoke and rollback

After approval and manual deployment, record verified URLs and build SHAs. Check the demo banner, direct dashboard links, sign-in, refresh, sign-out, Secure/HttpOnly session attributes, blocked requests from unapproved origins, rejected writes without CSRF, facility scoping, and polling recovery. Repeat the designated multi-role rehearsal with synthetic data. On failure preserve evidence and follow the safe rollback sequence above before restoring the reviewed previous revision. [Deployment checklist](../../deploy/DEPLOYMENT_CHECKLIST.md)
