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

### Local Development with Docker Compose

```bash
# Copy environment file
cp .env.example .env
# Edit .env with your values (or use defaults)

# Start all services
docker compose up --build

# Services:
# - API: http://localhost:8000
# - Frontend: http://localhost:5173
# - PostgreSQL: localhost:5432
# - Redis: localhost:6379 (optional profile)
```

### Backend Only

```bash
cd backend
pip install -r requirements.txt
alembic upgrade head
python -m app.cli.seed
uvicorn app.main:app --reload
```

### Frontend Only

```bash
cd apps/web
npm install
npm run dev
```

### Run Tests

```bash
# Backend tests (requires PostgreSQL)
cd backend
pytest tests/ -v

# Frontend tests
cd apps/web
npm test
```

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

A stable public prototype URL is deployed for hackathon submission. See `docs/05-operations/DEPLOYMENT_GUIDE.md` for deployment details.

## License

Internal hackathon project. Synthetic demonstration only.