# PranaRoute — Not the nearest hospital. The right hospital, sooner.

**Version:** 1.1 | **Date:** 2026-12-07 | **Status:** Proposed operations/repository documentation; application not verified.

PranaRoute is a proposed emergency logistics and decision-support system for trained ambulance crews, dispatchers and receiving hospitals. It compares eligible destinations using travel time, estimated readiness on arrival and expected treatment delay (ETT), requests hospital acknowledgement, and coordinates staffed resource bundles without double allocation.

> **DEMO ONLY — SYNTHETIC DATA.** This repository documentation does not authorize clinical deployment, real ambulance dispatch, diagnosis, treatment advice, actual patient records or live hospital capacity claims. The crew retains authority; necessary transport and care never depend on software acceptance.

## Current status

Seven documentation batches are integrated in this package (47 Markdown files). Application code, deployment, test execution and clinical validation are not established by this release. The recorded baseline is 0/33 development tasks DONE and 0/8 milestone gates passed. See [PROGRESS](docs/06-tracking/PROGRESS.md) for authoritative task evidence and [NEXT_STEPS](docs/06-tracking/NEXT_STEPS.md) for continuation. No verified public URL, repository remote or demo credentials are provided.

The next engineering task is **DEV-001 / MS00**: verify organizer pre-build permissions, designate owners and review outstanding decisions. Only advance to scaffold creation (DEV-002) after permission and gate evidence. Use [AGENTS.md](AGENTS.md) for all AI-assisted work.

## Intended MVP

| Area | P0 deliverable | Deferred / conditional |
|---|---|---|
| Destination choice | Synthetic suspected-STEMI logistics pathway, capability gate, readiness forecast, ETT explanation | Other pathways, clinical validation |
| Routing | Deterministic route fixtures, explicit route unavailable state | GraphHopper and permitted offline geometry (P1) |
| Coordination | Authenticated hospital response, 60-second request lifecycle, PostgreSQL atomic bundle holds, crew-directed fallback | Routine atomic swap (P1), live partner integrations |
| Interfaces | Crew, dispatch and hospital screens with scoped pre-alerts; essential demo controls | Full simulator UI, family tracking |
| Reliability | Persisted events and snapshot/poll recovery, real DB concurrency tests | Optional reliability learning and simulation comparison |

The 18-hour build is intended for 3–4 developers. P1 may begin only after mandatory P0 gates pass; no P2 work during the event. See [PROJECT_SCOPE](docs/01-planning/PROJECT_SCOPE.md).

## Architecture at a glance

```mermaid
flowchart LR
  UI[React role-specific web UI] --> API[FastAPI modular monolith]
  API --> R[Capability / forecast / ETT]
  API --> C[Request and resource coordination]
  R --> F[Fixture routing provider]
  C --> DB[(PostgreSQL)]
  R --> DB
  DB --> E[Committed events / outbox]
  E --> UI
  E -. optional transport .-> REDIS[Redis cache / pub-sub]
```

PostgreSQL is the single authority for capacity and incident state; Redis never grants a hold. An alternate offer is not a reservation. Expired or disconnected status cannot be presented as live confirmation. Real geography, if added, does not make synthetic readiness real. Planned stack: React 18, TypeScript, Vite, Tailwind, FastAPI, SQLAlchemy, Alembic, PostgreSQL; MapLibre or local schematic. Exact dependency pins are pending validation.

## Getting started (after authorization and scaffold)

Read [ENVIRONMENT_SETUP](docs/03-development/ENVIRONMENT_SETUP.md) and [DEPLOYMENT_GUIDE](docs/05-operations/DEPLOYMENT_GUIDE.md). The following is a proposed future entry sequence, not a working command guarantee:

1. Confirm event rules and team approvals; review DEV-001.
2. Obtain the actual authorized repository and confirm local tooling. Do not invent a clone URL.
3. After DEV-002–005 produce the required files, configure a local `.env`, build services, apply reviewed migrations, seed the isolated demo DB and start the role UI using the deployment guide.
4. Use the scoped seeded demo accounts provisioned by the team; do not put passwords in this README.
5. Rehearse the workflow in [DEMO_GUIDE](docs/05-operations/DEMO_GUIDE.md), run the mandatory tests and record exact evidence before release.

No external account or provider API key should be needed for P0. Do not import real patient data, public tile caches or unofficial real hospital identifiers.

## Documentation index and reading order

| Category | Entry documents |
|---|---|
| Foundation | [Overview](docs/01-planning/PROJECT_OVERVIEW.md), [v4 master plan](docs/01-planning/MASTER_PLAN.md), [scope](docs/01-planning/PROJECT_SCOPE.md), [requirements](docs/01-planning/REQUIREMENTS.md), [constraints](docs/01-planning/CONSTRAINTS.md), [feasibility](docs/01-planning/FEASIBILITY.md) |
| Technical | [Architecture](docs/02-design/SYSTEM_ARCHITECTURE.md), [stack](docs/02-design/TECH_STACK.md), [modules](docs/02-design/MODULE_SPECIFICATIONS.md), [database](docs/02-design/DATABASE_SCHEMA.md), [API](docs/02-design/API_SPECIFICATIONS.md), [algorithms](docs/02-design/ALGORITHM_DESIGN.md), [data flow](docs/02-design/DATA_FLOW.md), [UI](docs/02-design/UI_UX_SPECIFICATIONS.md), [simulation](docs/02-design/DATA_AND_SIMULATION.md) |
| Execution | [Development guide](docs/03-development/DEVELOPMENT_GUIDE.md), [roadmap](docs/03-development/ROADMAP.md), [implementation plan](docs/03-development/IMPLEMENTATION_PLAN.md), [tasks](docs/03-development/TASKS.md), [coding standards](docs/03-development/CODING_STANDARDS.md), [folder structure](docs/03-development/FOLDER_STRUCTURE.md), [environment](docs/03-development/ENVIRONMENT_SETUP.md), [Git](docs/03-development/GIT_WORKFLOW.md) |
| AI agents | [AGENTS](AGENTS.md), [context](docs/07-ai-context/PROJECT_CONTEXT.md), [instructions](docs/07-ai-context/AI_INSTRUCTIONS.md), [rules](docs/07-ai-context/IMPLEMENTATION_RULES.md), [handoff](docs/07-ai-context/HANDOFF.md), [prompts](docs/07-ai-context/PROMPT_LIBRARY.md) |
| Quality | [Testing](docs/04-quality/TESTING_STRATEGY.md), [acceptance](docs/04-quality/ACCEPTANCE_CRITERIA.md), [validation](docs/04-quality/VALIDATION_PLAN.md), [risks](docs/04-quality/RISK_REGISTER.md), [security](SECURITY.md) |
| Tracking | [Progress](docs/06-tracking/PROGRESS.md), [decisions](docs/06-tracking/DECISIONS.md), [issues](docs/06-tracking/ISSUES.md), [session log](docs/06-tracking/SESSION_LOG.md), [next steps](docs/06-tracking/NEXT_STEPS.md), [future scope](docs/06-tracking/FUTURE_SCOPE.md) |
| Operations | [Deployment](docs/05-operations/DEPLOYMENT_GUIDE.md), [user guide](docs/05-operations/USER_GUIDE.md), [demo guide](docs/05-operations/DEMO_GUIDE.md), [troubleshooting](docs/05-operations/TROUBLESHOOTING.md), [contributing](CONTRIBUTING.md), [changelog](CHANGELOG.md) |

Authority: the v4 master plan controls clinical boundaries, scope and semantics; reviewed design contracts refine it; task and tracking documents record work and evidence. Conflicts must be escalated to the designated owner, not silently resolved. The original Redis-lock slide design is superseded.

## Package integration

This integrated package already contains all seven batches and the updated tracking/handoff checkpoint. Extract into a clean directory, or review differences before merging into an existing repository. Do not overwrite existing user edits. No DEV task is marked complete. See [CHANGELOG](CHANGELOG.md).

## Team, licensing and reporting

Original concept: Team Crazzy, Vidyavardhini's College of Engineering and Technology (VCET), Vasai. Owner slots A–D are not confirmed individual assignments. Project license, redistribution permissions, partner agreements and production responsibility are not settled; do not assume that open-source dependencies imply an open-source project license. Respect third-party attribution and event rules. Report security issues privately through the team-designated channel once confirmed; see [SECURITY](SECURITY.md). No real clinical benefit or compliance claim is made.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 07 documentation; no runtime evidence claimed |
| 1.1 | 2026-12-07 | Integrated all seven batches and refreshed continuation checkpoint |


## Autonomous development launch

[Master prompt](docs/07-ai-context/MASTER_PROMPT.md) · [Work packages](docs/07-ai-context/WORK_PACKAGES.md) · [Quality gates](docs/07-ai-context/QUALITY_GATES.md) · [Execution state](docs/07-ai-context/EXECUTION_STATE.md). Canonical repository: https://github.com/TusharBhoir60/PranaRoute. Public prototype URL: **not deployed**; update only after verified hosted smoke. 47 original Markdown documents plus seven autonomous execution documents.
