# PranaRoute — Local deployment runbook

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed operations/repository documentation; application not verified.

**Authority:** [ENVIRONMENT_SETUP](../03-development/ENVIRONMENT_SETUP.md), [TECH_STACK](../02-design/TECH_STACK.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md), [SECURITY](../../SECURITY.md). Commands assume the proposed scaffold, not existing executable files. Local synthetic demo is the only P0 deployment target.

## 1. Preconditions and operator ownership

Confirm DEV-001 event permission; reviewed dependency pins, fixture version, finite hold cap and auth scheme; actual repository revision and build owner; isolated demo DB; available laptop resources; no real data or provider credentials. A/D operator slots review migrations, auth and release evidence. No public endpoint, cloud account or partner service is required. Use a single same-origin web/API proxy; keep PostgreSQL internal, bind local web/API ports to loopback. Redis optional; default P0 must operate without it.

| Service | Proposed configuration | Readiness criterion |
|---|---|---|
| db | PostgreSQL 16 proposed, internal 5432, named volume | Accepts DB connection, intended schema migration head |
| backend | FastAPI, localhost:8000 | `/health/live` responds; `/health/ready` verifies DB/migrations (proposed endpoints) |
| web | React/Vite, localhost:5173 | Correct app build, demo banner, scoped sign-in and API proxy |
| redis | optional internal 6379 | If enabled, transport available or degraded-to-polling explicitly |

Exact image versions, service names, ports and endpoints must be verified in MS01. No hosted deployment URLs assumed.

## 2. Fresh installation sequence

From the authorized repository root, only after the relevant scaffold and migration files exist:

```sh
 git --version
 docker version
 docker compose version
 python --version
 node --version
 npm --version
```

Inspect `.env.example`, Compose configuration, actual pinned lockfiles and host OS. Create `.env` without overwriting an existing local configuration. On POSIX, for a fresh setup only:

```sh
cp .env.example .env
# Edit placeholders and generate local secrets before startup.
docker compose config --quiet
docker compose up -d db
docker compose ps
```

Verify APP_ENV=demo, DEMO_MODE=true, fixture routing, correct isolated DATABASE_URL, positive request TTL 60s, hold minimum 1200s, ETA buffer 600s and reviewed finite maximum hold duration; exact policy/ruleset versions; no real integrations enabled. Never use a placeholder signing secret, expose DB credentials to frontend or commit `.env`. Check database health with the reviewed Compose healthcheck. Do not print configuration containing secrets.

```sh
docker compose build backend web
docker compose run --rm backend alembic upgrade head
docker compose run --rm backend python -m app.cli.seed --scenario baseline
docker compose up -d backend web
docker compose ps
```

Run migrations once through the designated owner; verify target, current migration state and backups as needed. `app.cli.seed` is the proposed CLI, to be implemented and verified by DEV-005. It must refuse non-demo databases, validate provenance and seed idempotently. Do not auto-reset on every restart. If schema or seed contract differs, follow the reviewed implementation and update this guide, not an invented workaround.

## 3. Startup verification and readiness gate

| Check | Required evidence | Failure action |
|---|---|---|
| Environment | actual Git SHA, versions, fixture/policy/rule config | stop on unresolved configuration |
| Migration | reviewed Alembic head and clean application startup | inspect sanitized logs, review migration |
| Database | real PostgreSQL readiness; persistent data after refresh | no new hold if DB down |
| UI/API | browser shows synthetic demo banner, actual proxy health | resolve origin/build mismatch |
| Auth | individual crew, dispatch and hospital sign-in; cross-facility denied | stop demo if object isolation fails |
| State | deterministic baseline fixture, no accidental old active requests | controlled reset only on isolated target |
| Recovery | poll/snapshot works with optional Redis/WS absent | no live confirmation if stale |

Use actual health paths after implemented. Example local smoke requests (proposed):

```sh
curl --fail http://localhost:8000/health/live
curl --fail http://localhost:8000/health/ready
```

HTTP 200 on a health endpoint is not evidence of authorized workflow, resource integrity or release acceptance. Complete T01–T09, T10a, T11a, T12, T13a, T14 plus required NFR checks before P0 approval. Use [DEMO_GUIDE](DEMO_GUIDE.md) for rehearsal. Test commands are in [ENVIRONMENT_SETUP](../03-development/ENVIRONMENT_SETUP.md); isolate disposable test database from demo records.

## 4. Restart, migration and shutdown

Before change: record revision, migration state, sanitized configuration version and fixture manifest; preserve a reviewed local backup if persistent data matters. Stop writes before a risky migration; follow owner-approved recovery, not an automatic downgrade. Build and migrate the new revision once, then repeat readiness checks and affected acceptance tests. If migration cannot be safely reversed, recover a verified backup into a separate isolated database under approval; never restore over unknown live data.

```sh
docker compose ps
docker compose logs --tail=100 backend
# Review and redact sensitive output before sharing.
docker compose down
```

`down` retains named volumes; do not use `down -v`, drop DB, destructive reset or prune blindly. Restart via reviewed Compose commands. On reconnect fetch authoritative snapshots and check expiry. Cache or stale event delivery is not confirmation. If database failure occurs during accept, treat outcome as unknown until refreshed; retry the identical key only if authorized and valid. If DB unavailable, block new confirmations and show manual coordination. Never switch allocator to Redis.

## 5. Optional staging (after P0 passes)

Local demo remains primary. Staging requires explicit organizer/team permission, reviewed secret management, TLS, secure cookie/CSRF/Origin settings, private database access, resource limits, backup/restore verification and documented network/hosting costs. Apply migration through one controlled job. Disable public self-registration and real adapters; restrict access to authorized demo participants. Verify map/data licensing if used. No real patient information even on staging. Perform P0 regression and auth/scope checks on the actual deployment; record the URL only after verified access. Do not present staging as production or a clinical pilot.

## 6. Release and evidence record

Use MS05 and MS07 release decisions in acceptance criteria; P1 features require relevant optional checks and P0 regression. At hour 16 freeze features. Record actual SHA, tool/image versions, config/fixture hashes (not secrets), startup commands and exit codes, migration head, sanitized health output, tests including failures/unrun, scoped role checks, known limitations, reviewer, and local backup walkthrough. If blocked, label incomplete and retain safe demo subset. A recording is a backup, not proof of live operation. See [TROUBLESHOOTING](TROUBLESHOOTING.md) and [SECURITY](../../SECURITY.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 07 documentation; no runtime evidence claimed |
