# PranaRoute — Development session history

**Version:** 1.2 | **Date:** 2026-12-08 | **Status:** Application sessions S-009 and S-010 recorded with real command evidence.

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
| S-011 | 2026-12-09 | BUILD/QA | Stabilized `test/p0-browser-validation` (PR #13): fixed loopback `navigator.onLine` stale-state bug, JSON `ALLOWED_ORIGINS` parsing, offline font console errors, Dispatch draft/alerts/crews API, ETT/timeline details, same-destination no-op, and expanded acceptance tests | `ruff check` & `ruff format --check` clean; `deploy/check_config.py` & `docker compose config --quiet` ok; `pytest` → 59/59 passed (local PostgreSQL 14.25); `npm run lint`, `tsc --noEmit`, `vitest run` (9/9), `npm run build` (incl. `VITE_DISABLE_WEBSOCKET=true`) passed; `npx playwright test` → 22/22 passed |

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
