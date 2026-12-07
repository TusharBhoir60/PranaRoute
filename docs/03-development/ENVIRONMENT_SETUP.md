# PranaRoute — Local development environment

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed execution specification; not implementation evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md) (v4), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md). Batch 01–02 technical contracts control behavior. Execution IDs, branch names, task estimates and commands below are proposed team conventions. Synthetic demonstration only; check organizer pre-build permissions before implementation.

## 1. Prerequisites and version check

Baseline: local Docker Compose v2, Git, Python and Node/npm. Batch 02 proposes Python 3.12, PostgreSQL 16 and Node 22; verify actual supported versions and pin exact versions in lockfiles/images at MS01. React 18, Vite, TypeScript and Tailwind as in design. No cloud accounts, API keys or real data needed for P0. Check organizer permissions first. Commands below are proposed templates for the future scaffold; no command has been run on a PranaRoute application by this documentation batch.

```sh
git --version
docker version
docker compose version
python --version
node --version
npm --version
```

On Windows use Docker Desktop with WSL2 if supported, or a consistent shell; verify paths and line endings. Ensure Docker daemon, free disk, memory and unused ports. Team records actual OS/tool versions, not assumed support. No fixed hardware budget established.

## 2. Proposed Compose contract

| Service | Proposed endpoint | Notes |
|---|---|---|
| db | internal 5432 | PostgreSQL; named local volume; isolated test DB |
| backend | localhost:8000 | FastAPI; DB readiness check; no real adapters |
| web | localhost:5173 | Vite dev server; same-origin proxy to backend |
| redis | optional internal 6379 | notification/cache only; default startup independent |

Expose only development ports on localhost where possible. DB credentials never public; no host DB port required unless explicitly needed. `/health/live` and `/health/ready` proposed infrastructure endpoints (not frozen business contracts); readiness checks DB and migration state, optional Redis degradation distinct. Validate exact service names and health endpoints at MS01.

## 3. Configuration template (placeholder values)

```dotenv
APP_ENV=demo
DEMO_MODE=true
DATABASE_URL=postgresql+psycopg://<local_user>:<local_password>@db:5432/<demo_db>
REQUEST_TTL_SECONDS=60
HOLD_MIN_SECONDS=1200
HOLD_ETA_BUFFER_SECONDS=600
HOLD_MAX_SECONDS=<team_approved_finite_cap>
ROUTING_PROVIDER=fixture
POLICY_VERSION=<reviewed_demo_policy_version>
RULESET_VERSION=<reviewed_synthetic_ruleset_version>
ALLOWED_ORIGINS=http://localhost:5173
# REDIS_URL optional; session/signing secrets generated locally
```

Driver URL must match selected driver (proposed psycopg); placeholders must be replaced locally, never commit real values. Require non-demo startup rejection, valid positive limits, approved cap and strong session secret. Do not allow fallback default passwords outside isolated demo; seed accounts individual and scoped. `.env.example` only placeholders, `.env` ignored; document frontend environment keys separately, never expose server secrets in `VITE_*`.

## 4. Bootstrap after scaffold exists

```sh
# From repository root, after reviewed .env.example / Compose files exist
cp .env.example .env
# Edit placeholders locally before proceeding.
docker compose config --quiet
docker compose up -d db
docker compose ps
# After DB readiness and application build:
docker compose build backend web
docker compose run --rm backend alembic upgrade head
# Proposed CLI name; implement and verify at DEV-005:
docker compose run --rm backend python -m app.cli.seed --scenario baseline
docker compose up -d backend web
docker compose ps
```

Seed must refuse non-demo database, validate provenance and be idempotent, not silently reset. Migration runs once under designated owner, not concurrently in every process. Clean startup requires healthy DB, API scoped login/snapshot and browser demo banner. Optional external network unavailable must not break default startup.

## 5. Host-based alternative (if team chooses)

```sh
cd backend
python -m venv .venv
# POSIX: source .venv/bin/activate ; PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# Separate terminal at repository root:
cd apps/web
npm ci
npm run dev
```

Use host-appropriate DATABASE_URL with a reachable DB; keep separate app/test config. Install from committed pinned dependencies only; commands assume proposed paths and app export. Do not run both host and Compose backend on same port.

## 6. Test and troubleshooting recipes

```sh
# Run after a dedicated disposable test database is configured.
docker compose run --rm backend python -m pytest -q
cd apps/web
npm ci
npm run test -- --run
npm run build
```

Confirm actual test script and test DB setup; concurrency tests must use real PostgreSQL and separate connections. Test harness must refuse demo/persistent database for destructive tests. If DB not ready inspect `docker compose ps` and sanitized logs; check migration heads, config and port conflict. If auth fails inspect role/account scope and cookie/CSRF/origin without dumping secrets. If Redis fails use polling, never grant holds through Redis. If route provider fails use labeled fixture or unavailable; no fake ETA. For clean shutdown `docker compose down` retains volumes; never use `down -v`, reset or drop DB without explicit confirmation of disposable target. See [TECH_STACK](../02-design/TECH_STACK.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 03 execution plan; no code or test execution claimed |
