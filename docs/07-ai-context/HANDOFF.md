# PranaRoute — Current handoff and session transfer protocol

**Version:** 1.8 | **Date:** 2026-12-10 | **Status:** Public self-service demo authentication and workspace isolation implemented on `feat/public-demo-auth` (from `main` `258cc8ed`): `78/78` backend Pytest tests, `13/13` Vitest tests, and `24/24` full-stack Playwright browser tests passing locally against real PostgreSQL. Pushing branch for PR creation and remote CI verification without modifying or deploying live hosted infrastructure.

## 1. Current state

The repository runs end-to-end against real PostgreSQL and FastAPI with production Vite bundling. PR #13 (`https://github.com/TusharBhoir60/PranaRoute/pull/13`) passed all 7 GitHub Actions CI jobs at `4980121` (`48216903242`), and release-hardening commit `3b59040` passed all expanded P0 + hosted credential hardening tests locally without altering P1 scope (`NOT_DEPLOYED`).

| Field | Current value |
|---|---|
| Active milestone | MS05 — P0 acceptance & release-hardening gate (`IN_REVIEW`) |
| Next candidate | Push to PR #13, verify final remote CI (PostgreSQL 16), and merge after maintainer review before manual hosted rollout |
| Mode | QA / REVIEW |
| Branch / base | `feat/public-demo-auth` / `main` (`258cc8ed`) |
| Owner | Autonomous engineering takeover; owner approval required before merge or hosted migration/deploy |
| Runtime/test evidence | Local (`feat/public-demo-auth`): `pytest` → `78/78` passed, `vitest` → `13/13` passed, `playwright` → `24/24` passed, Alembic `a4f9c2d1e8b3` round-trip + repeated seed passed |
| P0 gate | T01–T14 PASS; hosted seed requires private `DEMO_USER_PASSWORD`/`DEMO_USER_PASSWORDS`; T10 routine swap, T11 route cache, T13 GraphHopper, T15 NOT_APPLICABLE (P1 disabled) |
| P1/P2 | Not started |

## 2. Carry-forward decisions and blockers

Preserve PostgreSQL transactional bundles, clinician authority, synthetic-only data, role/object checks, explicit staleness, fixture routing first and event snapshot recovery. v4 supersedes original Redis bed allocator. Do not regress to universal ICU requirement or automatic triage. Proposed detailed contracts remain reviewable: dependency pins, auth/session/CSRF mechanism, maximum hold lifetime, alternate offer TTL, capacity reconciliation, unconfirmed handover, event replay/retention and mapping licenses. Organizer permissions, team ownership and hardware/toolchain unknown. No external credentials required P0. Clinical, legal and real integration validation out of scope and unresolved. See [MASTER_PLAN](../01-planning/MASTER_PLAN.md) §15 and [CONSTRAINTS](../01-planning/CONSTRAINTS.md).

New in this session: capacity contract implemented as documented (confirmed free count decremented only at handover), lock order frozen as incident → request/hold → capacity rows, password hashing uses `bcrypt` directly. Fixture preview mode explicitly separated from backend-connected mode (no silent fallback). Snapshot recovery endpoint implemented. Alternate offers created on timeout/reject with hospital acceptance required. Fixture routing with closure scenarios returns NO_ROUTE exclusion. Hold window uses route ETA from rank snapshot. WebSocket notifications with token auth. Transactional outbox delivery with exponential backoff. CSRF protection via double-submit pattern on all mutating endpoints. HospitalDashboard uses real facility_id. Deployment config uses external Supabase with correct hold timing (1200/600/3600).

## 3. Resume procedure for next agent

- Read [AGENTS](../../AGENTS.md), this handoff and [PROJECT_CONTEXT](PROJECT_CONTEXT.md). Locate current tracking documents if present. Inspect actual git status and branch if repo exists; preserve user changes. Do not assume directories in planned tree exist.
- Compare claimed progress with actual code and test evidence. If different, report mismatch and update only with verified evidence. Select next unblocked task from DEV-001–033. Read its FR/NFR/M/T mappings and relevant contracts.
- State mode, owner, scope and intended outputs. Do not start code before permission or silently decide unresolved safety/contract semantics. Use [PROMPT_LIBRARY](PROMPT_LIBRARY.md) for a bounded task packet.
- End with complete handoff below. When formal tracking documents are created, keep one canonical progress record and link this handoff to it; avoid duplicated inconsistent statuses.

## 4. Copyable handoff template

```text
Session date/time (UTC):
Agent / human owner / mode:
Task ID / milestone / module / FR / NFR / T IDs:
Organizer authorization reference (if BUILD):
Repository branch and initial HEAD / final HEAD:
Initial status and preserved user edits:
Task status (NOT_STARTED/READY/IN_PROGRESS/BLOCKED/IN_REVIEW/DONE):
Goal and acceptance assertions:
Changed paths with purpose:
Shared contract or migration changes / approval evidence:
Commands actually run, working dir, tool versions, exit codes:
Test matrix: passed / failed / not run; exact output/evidence paths:
Security, concurrency, privacy and synthetic-provenance checks:
Known defects, assumptions, open decisions, severity:
Rollback instructions (non-destructive first):
Next eligible task / dependency status / owner:
Required human review:
```

Include concise reproduction steps and sanitized snippets, not secrets, session tokens or actual clinical data. Separate mock/UI evidence from real DB evidence. Do not omit first-run failures just because rerun passes; note uncertainty. Link precise changed paths and revisions rather than copying all source. Do not mark DONE merely for passing one test; require review and relevant acceptance. On blocked task record reason and smallest safe next step; never promise asynchronous work.

## 5. Example (illustrative, not executed)

DEV-017 / MS03 / M07 / FR-06 / T04–07. Status BLOCKED until DEV-016 reviewed and committed; actual branch unknown; no commands run, tests NOT_RUN. Next action: verify dependency and freeze capacity-writer lock protocol with owner A, then implement atomic acceptance and real PostgreSQL race tests. No claim of working allocation.

Revision 1.0: first handoff at documentation stage; future sessions replace current-state section only with evidence and retain prior history in tracking.

Revision 1.1: integrated all seven documentation batches and refreshed the resume pointer; no application evidence.

Revision 1.2: replaced the current-state section with the verified application state, the CI and test evidence, and the open defect list (D-001 to D-017).

Revision 1.3: five feature branches complete with 43 backend tests; D-013, D-014, D-015, D-016, T09, T11, T13 addressed; CI pending on branches.

Revision 1.4: all seven feature branches merged; full stack integrated; CI green on main; P0 acceptance gate next.

Revision 1.5: all ten PRs merged; full stack integrated with CSRF, HospitalDashboard, alternate offer hospital acceptance, hold timing, Supabase config; CI green on main; deployment config ready.

Revision 1.6: P0 browser stabilization and CI run `48216903242` (7/7 jobs green) at `4980121`, followed by hosted credential hardening (`3b59040`: `DEMO_USER_PASSWORD`/`DEMO_USER_PASSWORDS`/`--rotate-passwords`, compiled bundle cleanup, `test_seed.py` 72/72 Pytest, 10/10 Vitest, 22/22 Playwright).

Revision 1.7: Public self-service demo authentication and isolated shared workspace coordination on `feat/public-demo-auth` (from `258cc8ed`): Alembic migration `a4f9c2d1e8b3`, `DemoWorkspace` isolation, `GET /auth/demo/options` & `POST /auth/demo` (`CREW`/`HOSPITAL`/`DISPATCH`, never `ADMIN`), rate limits/caps/cleanup, `PublicDemoPanel` + shared workspace bar, 78/78 Pytest, 13/13 Vitest, 24/24 Playwright passing locally.


## Current autonomous handoff

Use [MASTER_PROMPT](MASTER_PROMPT.md) and [EXECUTION_STATE](EXECUTION_STATE.md). Earlier single-task review instructions are superseded by continuous dependency-ready execution once DEV-001 authorization is accepted. Public prototype URL checkpoint is added; no URL verified.