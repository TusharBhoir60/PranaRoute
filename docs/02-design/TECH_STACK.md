# PranaRoute — Technology stack

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Selection matrix

Versions are families or proposed starting ranges, not claims about current releases/support. Resolve and pin exact versions during environment setup using compatible local builds and lockfiles. No new external provider dependency is required for P0.

| Component | Choice | Priority | Purpose / guardrail |
|---|---|---|---|
| Runtime | Python 3.12 proposed | P0 | Typed async API; validate dependencies |
| API | FastAPI + Pydantic v2 | P0 | OpenAPI contracts and validation |
| ASGI | Uvicorn | P0 | HTTP/WS, one process initially |
| Persistence | SQLAlchemy 2 + psycopg 3, Alembic | P0 | Transactional SQL and migrations; sync session in sync endpoints or consistent async sessions, never mix |
| DB | PostgreSQL 16 proposed | P0 | Row locks, constraints, outbox; real DB tests |
| Client runtime | Node.js 22 proposed | P0 | Build/test toolchain |
| UI | React 18 + TypeScript + Vite | P0 | Shared app, role routes |
| CSS | Tailwind | P0 | Responsive accessible controls; pin major/version |
| Server state | TanStack Query | P0 | Snapshots, invalidate on event, polling |
| Local UI state | React hooks | P0 | Forms and view state; Zustand only if justified |
| Map | Local schematic GeoJSON/SVG | P0 | No external map network required |
| Routing | FixtureRoutingProvider | P0 | Deterministic geometry, durations, closure labels |
| Packaging | Docker Compose v2 | P0 | Repeatable localhost startup |
| Backend test | pytest, httpx, real PostgreSQL | P0 | Unit, API, concurrency, failure tests |
| Frontend test | Vitest, Testing Library; Playwright if feasible | P0/P1 | Core UI assertions and browser walkthrough |
| Maps | MapLibre GL JS + authorized assets | P1 | Optional map rendering |
| Geo | PostGIS | P1 | Optional spatial queries |
| Route engine | GraphHopper flexible routing + clipped OSM | P1 | Optional real road geometry; benchmark first |
| Messaging | Redis | P1 optional | Notification/cache only, no locks for allocation |
| Offline | Service worker + IndexedDB | P1 | App shell/route, minimal drafts; no live offline holds |
| Hosting | Local first; cloud staging optional | P1 | Review secrets, TLS, latency, access before staging |
| Integration | FHIR/OHC CARE, WhatsApp/IVR/SMS | P2 | Future authorized adapters |

## 2. Dependency and reproducibility policy

Choose one package manager per ecosystem; proposed npm with package-lock.json and pip with pinned requirements/constraints (or uv lock if team already uses it). Commit exact lockfiles; use npm ci, reproducible Python install, pinned Docker image tags/digests after smoke test. Pin transitive dependencies via lock/constraints; avoid unreviewed version bumps. Prefer standard library math for forecasting; no heavy ML framework. Do not install real health integrations or external AI SDKs into P0. Do not put passwords into fixture repository; generate local secrets, .env ignored, .env.example placeholders. Keep simulated seed separate from schema migration.

## 3. Interfaces and configuration

Proposed config names (not actual secrets): DATABASE_URL, APP_ENV=demo, DEMO_MODE=true, REQUEST_TTL_SECONDS=60, HOLD_MIN_SECONDS=1200, HOLD_ETA_BUFFER_SECONDS=600, HOLD_MAX_SECONDS (team-approved finite cap), ROUTING_PROVIDER=fixture, POLICY_VERSION, RULESET_VERSION, ALLOWED_ORIGINS, REDIS_URL (optional). Validate numeric bounds at startup, refuse non-demo operation in MVP, fail if required config absent. Server UTC; UI local display. API base URL same-origin or explicitly allowlisted; Vite proxy in development. Auth design in API doc.

## 4. Selection gates

- Verify supported Python/Node/PostgreSQL and Docker availability on each laptop; document exact versions.
- Clean install, migrate fresh DB, seed fixture, start app and run a small API smoke test before parallel development.
- Confirm GraphHopper custom model behavior on a clipped extract and benchmark eight routes before enabling. No bulk-prefetch public tiles; record map attribution/license.
- Test without Redis and without network. Optional profiles cannot break default Compose.
- Review dependencies and licenses before packaging; no assertion of free cloud tiers, regulatory compliance or production readiness.

FR-09/11/13, NFR-02/05/09; C04/C07/C08/C10/C11. See [SYSTEM_ARCHITECTURE](SYSTEM_ARCHITECTURE.md), [DATA_AND_SIMULATION](DATA_AND_SIMULATION.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
