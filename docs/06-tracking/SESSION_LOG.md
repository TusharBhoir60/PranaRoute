# PranaRoute — Development session history

**Version:** 1.5 | **Date:** 2026-12-10 | **Status:** Application sessions S-009 through S-014 recorded with verified command and CI evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md). Synthetic demonstration only. Tracking conventions and new identifiers are proposed for team review.

## 1. Initial documentation record

Historical entries below summarize the documentation batches visible in this workspace; exact session start/end times, author identities, git revisions and command transcripts are not reconstructed. No coding or test execution is inferred. Dates refer to the document date, not measured elapsed work.

| Session ID | Date | Mode | Output | Evidence / limitations |
|---|---|---|---|---|
| S-001 | 2026-12-07 | Documentation | Batch 01: six foundation files | Files under docs/01-planning; v4 source preserved; original v3 row extraction not independently verified |
| S-002 | 2026-12-07 | Documentation | Batch 02: nine technical design files | Files under docs/02-design; implementation refinements proposed; no migrations run |
| S-003 | 2026-12-07 | Documentation | Batch 03: eight execution files | Files under docs/03-development; DEV-001–033 and MS00–07 planned, not executed |
| S-004 | 2026-12-07 | Documentation | Batch 04: six AI framework files | AGENTS.md and docs/07-ai-context; model assignments suggestions, no model performance verification |
| S-005 | 2026-12-07 | Documentation | Batch 05: five quality files | SECURITY.md and docs/04-quality; test specs only; no application test evidence |
| S-006 | 2026-12-07 | Documentation | Batch 06: six tracking files | docs/06-tracking; existing docs inspected; archive and links checked by creation script; no app repo or runtime verified |
| S-007 | 2026-12-07 | Documentation | Batch 07: seven operations/repository files | Original archive inspected; no runtime evidence |
| S-008 | 2026-12-07 | DOCS/PLAN | Merged 47 unique Markdown files; updated checkpoints and DEV-001 blocker | Archive integrity and relative Markdown paths checked; no local team machine, application repo, code or tests verified |

Current canonical status: [PROGRESS](PROGRESS.md). Open decisions and blockers: [DECISIONS](DECISIONS.md), [ISSUES](ISSUES.md). Resume pointer: [NEXT_STEPS](NEXT_STEPS.md). Do not copy project-wide status into every new session.

## 2. Application sessions

| Session ID | Date | Mode | Output | Evidence / limitations |
|---|---|---|---|---|
| S-009 | 2026-12-07 | BUILD | Repository bootstrap, Compose with PostgreSQL 16, backend and frontend scaffold, first CI workflow | Merged to `main` as `9d77e1b` through PR #1. Frontend build clean. No test evidence at that revision |
| S-010 | 2026-12-08 | BUILD/REVIEW | CI made green; backend lifecycle and object authorization repaired | `cd backend && DATABASE_URL=postgresql+asyncpg://pranaroute:pranaroute@localhost:5433/pranaroute_test pytest tests/ -q` → `39 passed in 14.93s`. `ruff check` and `ruff format --check` clean. CI run `47892233884`: six jobs green. Branch `fix/backend-correctness` (commits `ecad5b5`, `b4a9d76`) pushed for review. No independent reviewer yet |
| S-011 | 2026-12-09 | BUILD/QA | Stabilized `test/p0-browser-validation` (PR #13) through `4980121`: fixed loopback `navigator.onLine` stale-state bug, JSON `ALLOWED_ORIGINS` parsing, offline font console errors, Dispatch draft/alerts/crews API, ETT/timeline details, same-destination no-op, multi-role Playwright UI sync, and expanded acceptance tests | Remote CI run `48216903242` passed 7/7 jobs on PostgreSQL 16 (59 Pytest, 9 Vitest, 22/22 Playwright, Secret/Safety, Lint/Typecheck, Frontend Build, Docker Build) |
| S-012 | 2026-12-09 | BUILD/QA | Release-hardening commit `3b59040` on `test/p0-browser-validation` (PR #13): configurable private hosted seed credentials (`DEMO_USER_PASSWORD`/`DEMO_USER_PASSWORDS`/`--rotate-passwords`), legacy default remediation & custom password preservation, removed hardcoded `demo123` shortcuts from built frontend bundles, added `backend/tests/test_seed.py` (13 tests) & `App.test.tsx` test, updated `DEPLOYMENT_GUIDE.md`, `deploy/.env.example.backend`, `deploy/DEPLOYMENT_CHECKLIST.md`, and `deploy/check_config.py` | Local PostgreSQL 14.25: Ruff clean (66 files), `pytest` → 72/72 passed, CLI `APP_ENV=staging` seed lifecycle verified, `npm run lint`/`tsc --noEmit` clean, `vitest run` → 10/10 passed, Vercel build clean with 0 `demo123` matches in `dist/`, `npx playwright test` → 22/22 passed, `check_config.py` & `docker compose config --quiet` exit 0 |
| S-013 | 2026-12-10 | BUILD/QA | Public Self-Service Demo Authentication & Workspace Isolation on `feat/public-demo-auth` (from `258cc8ed` through `3e6bd5c`, PR #14) | Remote CI run `48489153808` passed 7/7 jobs on PostgreSQL 16 (78/78 Pytest, 13/13 Vitest, 24/24 Playwright, Secret/Safety, Lint/Typecheck, Frontend Build, Docker Build) |
| S-014 | 2026-12-10 | BUILD/QA | Post-review public-access safeguard hardening on `feat/public-demo-auth` (PR #14): PostgreSQL `pg_advisory_xact_lock` atomic workspace cap, right-to-left `TRUSTED_PROXY_CIDRS` IP resolution (no blind `X-Forwarded-For`), per-workspace incident cap (`PUBLIC_DEMO_MAX_INCIDENTS_PER_WORKSPACE=25`) & atomic multi-bucket mutation rate limits, `PUBLIC_DEMO_AUTH_ENABLED` defaulting `false` in `staging`/`production`, migration downgrade guard against live public data, `app.cli.purge_public_workspaces`, and updated rollout/rollback runbook | Isolated PostgreSQL 14: Ruff clean (70 files), `pytest` → 83/83 passed (11/11 in `test_public_demo_auth.py` including real PG concurrency), `alembic check` + `downgrade -1` + `upgrade head` + idempotent double `seed` + `purge_public_workspaces --check --assert-clean` exit 0, `npm run lint`/`tsc` clean, `vitest run` → 13/13 passed, Vercel build clean, `playwright test` → 24/24 passed, `check_config.py` & `docker compose config --quiet` exit 0 |

## 3. Session protocol

At start: read [AGENTS](../../AGENTS.md), [HANDOFF](../07-ai-context/HANDOFF.md), current progress and task requirements. Verify organizer permissions before BUILD; inspect actual repo if supplied, preserve user changes and note initial status. Assign one bounded task or documented review scope. Use UTC timestamps for future entries, local-time display only if explicitly labeled.

During: record changed paths, decisions, tests and evidence as they occur. Separate commands actually executed from suggested commands. Capture exact environment, exit codes, failures and reruns; sanitize logs. If a shared contract changes, stop parallel edits and obtain reviewer approval. Never include secrets or real patient payloads in notes or AI prompts.

At end: update PROGRESS, link issues/decisions, record next action and required review. Append a new immutable entry; corrections are dated addenda referencing the original. A new session cannot inherit a claimed PASS without verifying its revision and evidence.

## 4. Copyable session entry

```text
Session ID: S-___
Start/end UTC:
Human owner / agent / mode (PLAN, BUILD, REVIEW, QA, DOCS):
Task / milestone / module / FR / NFR / C / T IDs:
Permission evidence and scope:
Repo / branch / initial HEAD / final HEAD / dirty paths:
Objective and acceptance criteria:
Changed files and rationale:
Contracts or migrations changed / approval reference:
Commands actually executed (cwd, version, exit code):
Results (PASS, FAIL, BLOCKED, NOT_RUN, NOT_APPLICABLE) + evidence:
First-run failures, reruns and known limitations:
Issues opened/closed; decisions proposed/approved:
Rollback/recovery instructions:
Task status change and reviewer:
Next action, owner, dependencies:
```

## 5. Evidence naming convention (proposal)

Future evidence may be stored under a team-approved `evidence/<session-id>/<task-id>/` or linked CI artifact, with a small manifest recording commit, environment and test IDs. Do not create fake evidence directories or empty PASS reports. Avoid storing sensitive raw logs and large build output in Git; use sanitized summaries and permitted retention. Evidence paths are proposed, not existing artifacts.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 06 tracking baseline |
| 1.1 | 2026-12-07 | Recorded final batch and integration checkpoint |
| 1.2 | 2026-12-08 | Recorded the two application sessions with command evidence |
| 1.3 | 2026-12-09 | Recorded S-011 CI run `48216903242` (`4980121`) and S-012 release hardening (`3b59040`) evidence |
| 1.4 | 2026-12-10 | Recorded S-013 public self-service demo authentication (`3e6bd5c`) and CI run `48489153808` (7/7 jobs green) |
| 1.5 | 2026-12-10 | Recorded S-014 post-review public-access safeguards verification on `feat/public-demo-auth` |
