# PranaRoute — Testing strategy

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed quality specification; no implementation or test execution claimed.

**Basis:** [v4 master plan](../01-planning/MASTER_PLAN.md), [requirements](../01-planning/REQUIREMENTS.md), [tasks](../03-development/TASKS.md), [acceptance criteria](ACCEPTANCE_CRITERIA.md). Synthetic-only 18-hour demo. Proposed test organization below does not introduce a clinical standard.

## 1. Test objectives and layers

Prove deterministic decisions, transaction safety, scoped access, explicit degraded states and repeatable intake-to-handover workflow. P0 tests take precedence over optional maps/simulation; no coverage percentage substitutes for a missing critical assertion.

| Layer | Tools / environment | Essential coverage | Owner lane |
|---|---|---|---|
| Pure domain | pytest, deterministic clock/fixtures | T01–03, T13 route selection, numeric boundaries | B |
| Database integration | pytest, isolated real PostgreSQL, independent connections | T04–08, T10, migrations, rollback, outbox, uniqueness | A, D review |
| HTTP contract | FastAPI test client/ASGI harness with real DB for stateful paths | T06–09, T12, error envelopes, versions and sessions | A/D |
| UI component | Vitest, mocked frozen DTOs | offline/expired/offer states, controls, role displays and errors | C/D |
| Integrated workflow | Browser plus actual local API/DB; Playwright where available, manual documented checks otherwise | T09–14, refresh, reconnect, two users, handover | All |
| Evaluation (P1) | deterministic simulator/CLI | T15, seed isolation, calibration and metric denominators | B |

## 2. Environment and isolation

- DEV-001 permission and owner review first. Configure dedicated disposable test DB; verify host/database name and explicit test flag before migrations or cleanup. Never target standing demo or hosted DB. Do not use SQLite to prove PostgreSQL row locks.
- Pin versions and use one schema head. Fresh migrations, validated synthetic seed, reset only isolated test fixtures. For concurrency tests commit setup before workers and use separate transactions/sessions/connections; connection pool must actually support requested concurrency or document staged contention.
- Use controlled time for pure logic, server/database clock for production-like expiry tests. Avoid sleep-driven flakiness: coordinate workers using barriers and explicit lock-holder signals. For after-lock expiry use a bounded short test TTL or server-observed deadline and release only after it passes. Never change production TTL just to make tests pass.
- Record fixture revision, policy/rules versions, commit, dependency and DB versions, test command, exit code, test count and any skips. Keep logs sanitized.

## 3. Test suite work packets

| Packet | Tests | Key setup and oracle |
|---|---|---|
| TP-01 | T01–03 | Known capability flags and explicit route/backup matrix; hand-calculated readiness and ETT; deterministic ties |
| TP-02 | T04–07 | 20 distinct incidents with authenticated requests to same bundle; exactly one successful committed hold, other outcomes non-hold; query persisted allocations, events and free counts; retry same key; race capacity writer |
| TP-03 | T08–10 | expired and current holds, distinct actors, timeouts, alternate offer without allocation, diversion revision and swap rollback if enabled |
| TP-04 | T11–12 | disconnected session, delayed/duplicate/gapped events, stale UI, current snapshot, cross-crew/facility requests and unauthorized socket |
| TP-05 | T13–14 | fixture closure/no-route; real local role workflow from intake to arrival and handover; verify state after refresh |
| TP-06 | T15 | optional outcome dedup, inconclusive observation, same exogenous streams with independent policy state, held-out seeds |

### Concurrency oracle (TP-02)

1. Seed one facility with every resource needed for one bundle, and 20 separate current incidents and selected pending requests. Capture baseline capacity, holds and event counts. Authenticate each worker within its correct scope.
2. Synchronize accept attempts before lock acquisition. Start with independent connections; bound worker time and fail the test on exceptions/unaccounted outcomes. Do not accept a test that only sends sequential requests as proof of contention.
3. Inspect committed state in a fresh connection: one active unexpired hold, exactly one allocation per required resource with correct units, 19 non-hold results (expected business conflicts if no other fixture failure), free count unchanged on hold creation, one successful hold-created event/outbox and matching request state. Verify no orphan or partial allocations and no duplicate event on retry.
4. Repeat with capacity two and with one missing resource. Force expiry while waiting for a capacity lock; verify no grant after deadline. Run a simultaneous count reduction and allocation, check valid serialized order; reduce count below obligations and verify at-risk projection, no new conflicting grant. Inject rollback before commit and confirm no success notification or partial state. Test duplicate same key and mismatched payload, stale revision, release, expiry and consumption.

## 4. Degraded-state and negative testing

| Fault | Expected response |
|---|---|
| DB unavailable or transaction abort | No confirmed hold; explicit unconfirmed/error; safe retry with same key after recovery |
| Redis unavailable (if enabled) | Polling works from PostgreSQL, no second authority |
| Response lost after commit | Idempotent retry returns original result; fetch current snapshot, no duplicate allocation |
| Delayed sweeper | Expired holds excluded immediately; late acceptance/renewal denied |
| WebSocket drop or event sequence gap | Display disconnected/stale; snapshot+cursor recovery; duplicate invalidations harmless |
| Route provider unavailable | Explicit unavailable or labeled fixture where configured; manual coordination, no invented ETA |
| Malformed DTO/NaN/negative time | Controlled validation error; no mutation |
| Missing/expired session or foreign object | Denied; no sensitive payload or state change |

## 5. Execution procedure

After actual scaffold exists, use reviewed commands in [ENVIRONMENT_SETUP](../03-development/ENVIRONMENT_SETUP.md). Proposed commands: `docker compose run --rm backend python -m pytest -q` (only after test DB guard verified), `npm run test -- --run`, `npm run build` in apps/web. Add targeted test selectors based on actual test names; do not invent successful commands. Browser manual fallback must record browser version, role, fixture, actions and visible result, and cannot replace database concurrency assertions.

MS02: TP-01 and T13 fixtures. MS03: TP-02/03. MS04: scope and workflow integration. MS05/DEV-028: full P0 suite plus NFR checks. MS06: optional tests only after passing P0. MS07/DEV-033: rerun relevant regressions and whole P0 gate on final candidate. Failures, skipped P0 cases and unrun tests remain blockers. Preserve original failure evidence; rerun after fix rather than hiding intermittency.

## 6. Evidence record template

```text
Test ID / case / linked DEV task:
Commit / environment / fixture & policy revision:
Preconditions / steps / expected:
Actual output / command / exit code / artifact reference:
PASS | FAIL | BLOCKED | NOT_RUN | NOT_APPLICABLE (optional only):
Reviewer / issue / retest result:
```

See [VALIDATION_PLAN](VALIDATION_PLAN.md) for evidence and validation boundaries, [SECURITY](../../SECURITY.md) for negative authorization cases, and [RISK_REGISTER](RISK_REGISTER.md) for escalation.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 05 quality documentation; review before use |
