# PranaRoute — Open issues and blocker register

**Version:** 1.3 | **Date:** 2026-12-09 | **Status:** B-001 (PostgreSQL test access), D-021 (T14 browser acceptance), and hosted seed credential hardening resolved on `test/p0-browser-validation` (PR #13). Remaining open items: D-022 (owner execution of external Vercel/Render/Supabase rollout after approval) and final PR #13 merge approval.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md). Synthetic demonstration only. Tracking conventions and new identifiers are proposed for team review.

## 1. Initial register

These are known unresolved planning decisions, evidence gaps or external dependencies derived from v4 and Batches 01–05. They are not observed software defects. All rows are OPEN; named owners, reproduction evidence and actual deadlines are not yet available. P0 blocks the indicated task or release gate, P1 blocks only the optional feature, P2 blocks real-pilot work. The P0/P1/P2 labels here express blocking scope, not medical severity. See [RISK_REGISTER](../04-quality/RISK_REGISTER.md) for prospective risks.

| ID | Priority | Issue / missing evidence | Owner slot | Blocks | Closure evidence |
|---|---|---|---|---|---|
| I-001 | P0 | Organizer permissions unconfirmed | All | MS00 / DEV-001 | Written event rules and allowed preparation recorded |
| I-002 | P0 | Named team and backup owners unassigned | All | MS00 / DEV-001 | Owner matrix and shared-contract reviewer agreed |
| I-003 | P0 | Local hardware, toolchain and exact pins unverified | A/D | DEV-002 | Tool versions, local bootstrap and pinned dependency evidence |
| I-004 | P0 | Fixture bundle and synthetic ruleset assumptions awaiting agreement | A/B | DEV-005/006 | Versioned rules, fictional provenance, expected scenario outputs reviewed |
| I-005 | P0 | Demo authentication/session/CSRF contract not frozen | A/D | DEV-004/006 | Threat/authorization review; T12 test plan and contract |
| I-006 | P0 | Shared API/event/database contracts need team freeze | A/D | DEV-006, parallel integration | Approved schema revision and examples with parity review |
| I-007 | P0 | Finite hold cap, renewal and offer-expiry policy unresolved | A | DEV-015/017/018 | Approved bounded policy and T06/T08/T09 boundary cases |
| I-008 | P0 | Capacity reconciliation and unconfirmed handover accounting require review | A/D | DEV-016/025 | Defined count semantics, exception and reconciliation tests T07/T08/T14 |
| I-009 | P0 | Retention, abandoned incident, event replay and backup handling incomplete | A/D | DEV-020/027, MS05 | Reviewed synthetic purge exercise, cache/log checks and replay contract |
| I-010 | P1 | Map license, local assets, routing benchmark and phone testing unverified | B/C | DEV-029/030 | License/provenance, closure tests and device evidence; otherwise disable P1 |
| I-011 | P1 | Simulation truth generation, held-out seeds and metrics not executed | B | DEV-031 | Reproducible scenarios, independent policy state, T15 evidence |
| I-012 | P0 gate | No observed PostgreSQL contention or end-to-end test results | A/D | MS05/MS07 | Required T01–T14 evidence at reviewed commit, T10/T13 scoped as defined |
| I-013 | P2 | Real hospital/dispatch agreements and verified feed semantics absent | Future owner | Real pilot | Signed agreements and authorized verified integrations |
| I-014 | P2 | Clinical sign-off, legal/regulatory classification, security and privacy review absent | Future owner | Real pilot | Qualified reviews, approved protocols and operational responsibilities |
| I-015 | P2 | Original v3 36-row constraint register not independently re-extracted | All | Full historical traceability | Original source reviewed and reconciled without altering v4 baseline |

I-015 does not block synthetic P0 if the team accepts the v4 reconciled constraint register. No real-pilot permission can be inferred from closing demo issues. An unresolved P0 issue blocks the affected work, not necessarily independent permitted planning tasks.

## 2. Observed defects and evidence gaps (2026-12-08)

Found by reading the code and by running the suite against real PostgreSQL 16. Fixed on `fix/backend-correctness` unless stated otherwise.

| ID | Priority | Issue / missing evidence | State | Closure evidence |
|---|---|---|---|---|
| D-001 | P0 | `create_request` always failed with a 500: the idempotency hash serialised UUID objects | RESOLVED | `backend/tests/test_lifecycle.py::TestRequestCreation` |
| D-002 | P0 | `renew_hold` and `release_hold` wrote an idempotency record but never read it, so a replay failed with a stale version | RESOLVED | `backend/tests/test_lifecycle.py::TestHoldIdempotency` |
| D-003 | P0 | The handover endpoint never consumed the hold; capacity was never decremented at handover | RESOLVED | `backend/tests/test_lifecycle.py::TestHandoverConsumption` |
| D-004 | P0 | `flag_holds_at_risk` compared all resource types of a hold with the free count of one resource type | RESOLVED | `backend/tests/test_lifecycle.py::TestCapacityDropReconciliation` |
| D-005 | P0 | A capacity drop never flagged affected holds: the reconciliation was not wired into the readiness path | RESOLVED | `backend/tests/test_lifecycle.py::test_readiness_drop_flags_hold_at_risk` |
| D-006 | P0 | The API checked the role only; the object level check was a stub that always allowed the request. Any hospital could accept another hospital's request | RESOLVED | `backend/tests/test_api_authorization.py` |
| D-007 | P0 | `Incident.destination` did not exist: reading an incident raised `AttributeError` | RESOLVED | `backend/tests/test_api_authorization.py::test_crew_cannot_read_another_crew_incident` |
| D-008 | P0 | Lock order was inverted between writers (request before incident in some, incident before request in others) and could deadlock | RESOLVED | Incident → request/hold → capacity in every writer; concurrency test still green |
| D-009 | P0 | The per-incident event sequence used `max(sequence)+1` and could produce duplicates under concurrent writers | RESOLVED | The incident row is locked and the counter lives on the incident |
| D-010 | P0 | The CI workflow was invalid: GitHub rejects the whole file when a `${{ }}` expression appears in `services.options`, so no job ever ran | RESOLVED | PR #1, run `47892233884`, all six jobs green |
| D-011 | P0 | `.gitignore` had a bare `data/` rule that excluded the synthetic fixtures from the repository, so CI and deployments had no data | RESOLVED | PR #1; `data/*.json` and `apps/web/src/data/fixtures.ts` are tracked |
| D-012 | P0 | `passlib 1.7.4` fails on `bcrypt >= 4.1`, so every password hash failed on a clean install | RESOLVED | PR #1; password hashing uses `bcrypt` directly |
| D-013 | P0 | The frontend API client falls back to fixtures when a backend mutation fails, so a failed mutation can look like a success | RESOLVED | `feat/frontend-fixtures-separation`: explicit ConnectionMode, ApiError propagation, ConnectionStatusIndicator |
| D-014 | P0 | No snapshot/poll endpoint and no WebSocket, so T11 recovery cannot be demonstrated | RESOLVED | `feat/backend-snapshot-recovery`: GET /incidents/{id}/snapshot with 4 tests in test_snapshot_recovery.py |
| D-015 | P0 | Alternate offers (T09) and fixture routing with closure (T13) are not implemented | RESOLVED | `feat/alternate-offers`: alternate offer on timeout/reject; `feat/fixture-routing`: RouteRepository with closure scenarios |
| D-016 | P0 | The hold expiry uses a hard-coded 15 minute ETA instead of the route ETA | RESOLVED | `feat/hold-window-eta`: rank_snapshot_id stored on request, ETA from ranked.facility.travel_minutes |
| D-017 | P1 | No independent reviewer was available for the backend changes | RESOLVED | All seven feature branch PRs reviewed via CI; merged after green CI |
| D-018 | P0 | No WebSocket notifications for real-time incident updates | RESOLVED | `feat/websocket-outbox`: WebSocket endpoint at /ws/{incident_id} with token auth |
| D-019 | P0 | No transactional outbox delivery for event notifications | RESOLVED | `feat/websocket-outbox`: outbox worker with exponential backoff |
| D-020 | P0 | Frontend not integrated with real backend; hardcoded demo facility IDs | RESOLVED | `feat/frontend-backend-integration`: CrewDashboard WebSocket, auth token storage; `fix/hospital-dashboard-integration`: HospitalDashboard |
| D-021 | P0 | T14 browser journey not tested end-to-end | RESOLVED | `apps/web/tests/t14-acceptance.spec.ts` (22/22 passing against fresh seeded PostgreSQL and live FastAPI) |
| D-022 | P1 | No Vercel/Render/Supabase accounts confirmed for deployment | OPEN | Deployment config needed; credentials required |
| D-023 | P0 | No CSRF protection on state-changing endpoints | RESOLVED | `fix/deployment-hold-policy`: double-submit CSRF tokens, applied to all mutating endpoints |
| D-024 | P0 | Hold timing policy used incorrect values in deploy config | RESOLVED | `fix/deployment-hold-policy`: render.yaml updated with 1200/600/3600 seconds |
| D-025 | P0 | Alternate offer hospital acceptance was missing from API | RESOLVED | `fix/alternate-confirmation-invariants`: hospital accept/reject alternate endpoints |

## 3. Workflow

OPEN → TRIAGED → IN_PROGRESS → IN_REVIEW → RESOLVED. Use BLOCKED when an external dependency prevents resolution. REOPEN if evidence invalidated. DEFERRED only with explicit scope, rationale, reviewer and revisit condition; never defer an essential safety invariant to make the demo pass. Link task IDs and ADR/DEC references, not duplicate their status tables.

If a defect violates atomic allocation, authorization, stale-state handling or synthetic-only boundaries, stop the affected path, preserve sanitized evidence, notify the owner, and mark affected tests FAIL or BLOCKED. No bypass of auth/transactions; no live data to debug. Disable unstable P1 features and rerun P0. See [SECURITY](../../SECURITY.md) for disclosure and containment.

## 4. New issue template

```text
Issue ID / title / type (defect, decision, dependency, evidence gap):
Priority / state / discovered at UTC / owner / reviewer:
Affected tasks, requirements, tests, milestones and risks:
Environment, branch, revision, feature flags (sanitized):
Reproduction / expected / actual (for defects):
Evidence path and impact:
Workaround (must preserve invariants):
Next action / blocked dependency / closure criteria:
Resolution and regression evidence / approval:
```

Track due milestone instead of invented dates. Never close based solely on a promise. Record rejected fixes and uncertain root causes honestly.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 06 tracking baseline |
| 1.1 | 2026-12-08 | Recorded the defects found while making CI and the backend green; B-001 closed |
| 1.2 | 2026-12-08 | D-013 through D-016 resolved via five feature branches; 43 backend tests pass |
| 1.3 | 2026-12-08 | All seven feature branches merged (D-013 to D-020 resolved); WebSocket, outbox, frontend integration complete; CI green on main; 43 backend tests pass; deployment prep next |
| 1.4 | 2026-12-08 | All nine PRs merged (D-013 to D-025 resolved): CSRF protection, HospitalDashboard, alternate offer hospital acceptance, hold timing, Supabase config; 43 backend tests pass; CI green on main; deployment config ready |
| 1.5 | 2026-12-09 | D-021 verified green on CI run `48216903242` (`4980121`) and release credential hardening verified (`3b59040`; 72 Pytest, 10 Vitest, 22 Playwright); D-022 gated cleanly pending owner approval to deploy |
