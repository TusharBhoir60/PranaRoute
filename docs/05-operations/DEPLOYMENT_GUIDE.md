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

Set the runtime connection as a Render secret. Supply the synchronous URL in the authorized release operator's environment for migrations. After confirming the project and target database, run `python -m alembic upgrade head` and `python -m alembic current` from `backend/`. Run `python -m app.cli.seed` once against the designated synthetic database with the runtime URL and `DEMO_MODE=true`. Hosted databases are outside the Pytest and Playwright environments.

### Render Free in Singapore

Use `deploy/render.yaml` for the existing web service. Set the service root to the repository root, and keep Python 3.12, `/health`, and one Uvicorn worker. The build installs `backend/requirements.txt`. The start command enters `backend/`, so `data/` remains at the repository root for fixtures. Run migrations from the operator environment before starting the release. Render's pre-deploy command is a paid instance option. [Render Blueprint reference](https://render.com/docs/blueprint-spec) · [Render Python version](https://render.com/docs/python-version)

Set `DATABASE_URL`, a generated `SECRET_KEY`, and `ALLOWED_ORIGINS` using the verified Vercel HTTPS origin. Redis can remain unset. `APP_ENV=staging` enables Secure cookies and `DEMO_MODE=true` keeps the demonstration labeled synthetic. Verify Auto-Deploy is Off in the existing service's dashboard. The Blueprint also disables automatic deploys.

### Vercel Hobby

Use root directory `apps/web`, framework Vite, `npm ci`, `npm run build`, and output `dist`. Set `PRANAROUTE_RENDER_ORIGIN` in project settings to the verified Render HTTPS origin without a trailing slash. `apps/web/vercel.json` binds that setting to the HTTP API proxy and rewrites role deep links to the SPA. Vite flags are defined in that config and listed in `deploy/.env.example.frontend`. Keep signing secrets, database credentials, and private keys in backend or operator settings. [Vercel project configuration](https://vercel.com/docs/project-configuration/vercel-json#in-route-destinations)

The browser uses same-origin HttpOnly session cookies and a CSRF header for writes. HTTP snapshots and polling supply hosted incident updates. Local Vite and Compose use real WebSocket subscriptions as well as polling. Git-triggered deployments are disabled in `vercel.json`. [Vercel Git configuration](https://vercel.com/docs/project-configuration/git-configuration#turning-off-all-automatic-deployments)

### Hosted smoke and rollback

After approval and manual deployment, record verified URLs and build SHAs. Check the demo banner, direct dashboard links, sign-in, refresh, sign-out, Secure/HttpOnly session attributes, blocked requests from unapproved origins, rejected writes without CSRF, facility scoping, and polling recovery. Repeat the designated multi-role rehearsal with synthetic data. On failure preserve evidence and use the provider's reviewed previous application revision or a revert PR. Evaluate migration rollback separately with the designated owner. [Deployment checklist](../../deploy/DEPLOYMENT_CHECKLIST.md)
