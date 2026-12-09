# PranaRoute

**Intelligent Emergency Routing, Reliability-Aware Hospital Selection & Hospital-Confirmed Resource Coordination**

> **SYNTHETIC DEMO MODE** — Not for clinical use. Simulated data only. No real patient data, no real dispatch, no actual hospital capacity.

## Overview

PranaRoute is an 18-hour synthetic emergency logistics demonstration for 3–4 developers. It helps trained emergency crews and receiving hospitals coordinate emergency transport by:

- Filtering clinically suitable destinations based on capability gates
- Forecasting hospital readiness at arrival using report age + ETA
- Comparing expected treatment delays (ETT) with explainable rankings
- Coordinating authenticated hospital requests with 60-second time windows
- Atomically allocating staffed resource bundles via PostgreSQL transactions
- Handling expiry, fallback, diversion, and crew-confirmed destination changes
- Persisting events for snapshot recovery and audit

## Architecture

| Component | Technology |
|-----------|------------|
| Backend | FastAPI, SQLAlchemy, Alembic, asyncpg |
| Database | PostgreSQL 16 (sole capacity/coordination authority) |
| Cache | Redis (optional, never authority) |
| Frontend | React 18, TypeScript, Vite, Tailwind CSS |
| Routing | Deterministic fixture provider (GraphHopper optional P1) |
| Auth | JWT session cookies, role + object-level authorization |

## Repository Structure

```
PranaRoute/
  backend/              # FastAPI application
    app/                # API, models, services, repositories
    migrations/         # Alembic migrations
    tests/              # Pytest tests (unit, integration, concurrency)
  apps/web/             # React frontend
    src/                # Components, features, API client
  data/                 # Synthetic fixtures (hospitals, routes, scenarios)
  docs/                 # Planning, design, quality, tracking docs
  docker-compose.yml    # Local development stack
```

## Quick Start

### Local development with Docker Compose

From the repository root, start a fresh demo database, then migrate and seed it.

```bash
docker compose up -d --wait db
docker compose build backend web
docker compose run --rm backend python -m alembic upgrade head
docker compose run --rm backend python -m app.cli.seed
docker compose up -d --wait backend web
```

Open `http://localhost:5173`. FastAPI is available on `http://localhost:8000` and PostgreSQL on `localhost:5433`. See the runbook for testing, environment overrides and standalone deployment. [Deployment guide](docs/05-operations/DEPLOYMENT_GUIDE.md)

### Run the services outside Docker

With local PostgreSQL running, use the backend environment template and Python 3.12.

```bash
cd backend
python -m pip install -r requirements.txt
python -m alembic upgrade head
python -m app.cli.seed
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In a separate terminal at the repository root, install from the frontend lockfile and start Vite.

```bash
cd apps/web
npm ci
npm run dev
```

### Run tests

Set `APP_ENV=test` and point `TEST_DATABASE_URL` and `TEST_DATABASE_URL_SYNC` to a dedicated disposable local PostgreSQL database before running `python -m pytest` from `backend/`. For frontend unit tests, run `npx vitest run` from `apps/web/`. For browser acceptance, point the app at a separate fresh seeded database and run `npx playwright test` from `apps/web/`. [Verification commands](docs/05-operations/DEPLOYMENT_GUIDE.md#verification)

## Demo Accounts

| Login | Role | Password | Description |
|-------|------|----------|-------------|
| crew1 | Crew | demo123 | Ambulance crew member |
| crew2 | Crew | demo123 | Ambulance crew member |
| dispatch1 | Dispatch | demo123 | Emergency dispatcher |
| hospital1 | Hospital | demo123 | ER charge nurse |
| hospital2 | Hospital | demo123 | ER charge nurse |
| admin | Admin | demo123 | System administrator |

## Safety & Scope

- **No clinical claims**: Does not diagnose, prescribe, or guarantee treatment
- **No real data**: All patients, hospitals, and capacities are synthetic
- **Crew authority**: Crew controls destination; transport never gated on software hold
- **PostgreSQL authority**: All capacity decisions via transactional database locks
- **Synthetic labeling**: Every screen displays "SYNTHETIC DEMO MODE"

## Acceptance Tests (P0)

| ID | Test |
|----|------|
| T01 | Ineligible/unknown capability never verified suitable |
| T02 | Old predictions converge toward prior; age+ETA used |
| T03 | Known ETT example and break-even analysis |
| T04 | 20 concurrent attempts → exactly one active hold |
| T05 | Capacity 2 → two holds; missing resource → no partial |
| T06 | Idempotency; late/wrong revision → no allocation |
| T07 | Capacity drop race → serialized; obligations at risk |
| T08 | Expired hold cannot renew; handover consumes once |
| T09 | Timeout/reject → fallback; destination unchanged until crew |
| T10 | Failed swap rolls back; safety diversion without hold |
| T11 | Disconnect/reconnect → snapshot, no false live hold |
| T12 | Cross-facility authorization denial |
| T13 | Routing closure → explicit unavailable fallback |
| T14 | Complete intake-to-handover journey |

## Deployment

Hosted deployment requires P0 acceptance and release approval. [Deployment guide](docs/05-operations/DEPLOYMENT_GUIDE.md)

## License

Internal hackathon project. Synthetic demonstration only.
