# PranaRoute — Repository layout and ownership

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed execution specification; not implementation evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md) (v4), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md). Batch 01–02 technical contracts control behavior. Execution IDs, branch names, task estimates and commands below are proposed team conventions. Synthetic demonstration only; check organizer pre-build permissions before implementation.

## 1. Proposed monorepo

```text
PranaRoute/
  README.md                     # future Batch 07
  AGENTS.md                     # future Batch 04; repository agent rules
  .gitignore
  .env.example                   # placeholders only
  docker-compose.yml
  docs/
    01-planning/                 # Batch 01 (exists in package)
    02-design/                   # Batch 02 (exists in package)
    03-development/              # Batch 03 (this package)
    04-quality/                  # future
    05-operations/               # future
    06-tracking/                 # future
    07-ai-context/               # future
  backend/
    Dockerfile
    requirements.in              # proposed dependency input
    requirements.txt             # proposed pinned dependency set
    alembic.ini
    migrations/
      versions/
    app/
      main.py                    # factory, middleware, routers
      api/v1/                    # HTTP / WS adapters
      core/                      # config, auth, errors, clock
      models/                    # SQLAlchemy tables
      schemas/                   # Pydantic commands and role DTOs
      repositories/              # data access and locking
      services/                  # incidents/readiness/ranking/coordination/diversion
      adapters/                  # routing, fixture feed, future external providers
      events/                    # outbox, sequence and scoped notification
      cli/                       # seed and maintenance commands
    tests/
      unit/
      integration/
      concurrency/
      api/
  apps/web/
    Dockerfile
    package.json
    package-lock.json
    src/
      api/                       # generated or reviewed DTOs, client, errors
      features/
        crew/
        dispatch/
        hospital/
        admin/
      components/                # shared presentation controls
      pages/                     # role-aware page entrypoints
      i18n/                      # externalized strings
      offline/                   # P1 only; permitted cache
    tests/                       # test organization proposed
  data/
    hospitals.json
    readiness.json
    routes.json
    flood_zones.geojson
    scenarios.json
    rules/                       # versioned synthetic pathway and provenance
  simulation/                    # P1, independent policy environments
  infrastructure/
    graphhopper/                 # P1, licensed assets/config only
  scripts/                       # repeatable dev/test/rehearsal commands
```

Only documentation is delivered now; the source tree above is a plan, not a claim of existing files. Optional directories may be absent until their task starts. Preserve case and relative links when extracting packages. No duplicate `src` trees or shadow schema definitions.

## 2. Ownership and boundaries

| Path | Lead | Restrictions |
|---|---|---|
| backend/app/core, models, repositories, migrations | A | Single migration owner; all writers follow locks |
| backend/app/services/incidents, coordination, diversion | A | No direct frontend access to DB |
| backend/app/services/readiness, ranking; adapters/routing; data | B | Capacity writers reviewed by A; synthetic provenance |
| apps/web/src/features/crew and dispatch | C | Shared client contracts reviewed with D |
| apps/web/src/features/hospital; backend/app/events and privacy schemas | D | Scope/allowlists; integration with A |
| simulation, optional infrastructure | B | P1 only after gate; no clinical efficacy claim |
| shared contracts, docs and root config | designated integrator | Review changes before parallel consumers rebase |

## 3. Generated and local-only files

Commit migrations, lockfiles, small deterministic synthetic fixtures and contract examples. Ignore `.env`, secrets, virtualenvs, node_modules, dist, coverage, caches, DB volumes, local map extracts unless licensed and deliberately packaged, raw logs and generated private payloads. Keep test evidence sanitized and tie to commit, commands and versions; do not commit massive exports or credentials. Keep data provenance and licenses with assets. Prefer generated API types with a documented regeneration command; if manually maintained, enforce parity review and tests. See [ENVIRONMENT_SETUP](ENVIRONMENT_SETUP.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 03 execution plan; no code or test execution claimed |
