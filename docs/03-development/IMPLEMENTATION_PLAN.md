# PranaRoute — Sequential implementation plan

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed execution specification; not implementation evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md) (v4), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md). Batch 01–02 technical contracts control behavior. Execution IDs, branch names, task estimates and commands below are proposed team conventions. Synthetic demonstration only; check organizer pre-build permissions before implementation.

## 1. MS00–01: initialize and freeze interfaces

Confirm pre-build permissions, roles, versions, license and fixture assumptions. Decide finite HOLD_MAX_SECONDS, authority for dispatch assist and unresolved handover/retention policy before corresponding code. Record decisions; unresolved real-pilot items stay out of scope. Create the monorepo per [FOLDER_STRUCTURE](FOLDER_STRUCTURE.md). Set up local Compose with PostgreSQL and API/web; Redis optional profile. Add config validation, synthetic-only startup guard, seeded individual accounts and role/object checks. Establish migrations, explicit constraints and indexes; use separately invoked idempotent seed. Freeze Pydantic/TypeScript DTOs, error envelope, endpoints and event examples from Batch 02. Test empty and seeded startup. Mocks must be labeled; remove runtime mock substitution from integrated P0 flows.

## 2. MS02: deterministic intelligence and intake

Implement pure capability gate, clinician-entered pathway and manual/stabilization fallback; no automated diagnosis. Separate observed from received time; verify source/version; missing or conflicting data not authoritative. Implement fixture RoutingProvider with unavailable results and source/version. Implement arrival-time forecast with report reliability option and prior fallback. Compute explicit ETT success/failure branches, deterministic ties, unresolved backup risk and why cards; persist versioned snapshots. Run known example/break-even, stale/open/full convergence, wrong capability, no route and no backup tests. Incident service supports draft, crew intake, destination revision and EN_ROUTE without acceptance. No policy coefficients silently tuned to showcase results.

## 3. MS03: coordination and resource consistency

Implement request lifecycle with 60-second server window, one PENDING per incident and idempotent commands. Accept selected destination in PostgreSQL transaction; alternate acceptance is offer only. Acquire incident lock, then owned request/hold rows and sorted capacity rows; reread server wall-clock and versions after waits. All bundle resources must pass. Include live unconsumed holds only; partial unique constraints and explicit expired-row transition. Commit event/outbox/audit and minimal idempotency result atomically; publish after commit. No Redis fallback. Handle capacity drop without reverse lock order; authoritative snapshot exposes risk. Implement timeout/rejection next-candidate offer without destination change; safety diversion can proceed unconfirmed. Renew/release only authorized; expiry irreversible; handover consumes once; unconfirmed handover accounting per reviewed policy. Test 20 concurrent attempts, capacity two, missing bundle unit, retries, late accepts, version mismatch, drop and failure injection.

## 4. MS04: integrate browser roles

Use generated or manually synchronized TypeScript DTOs validated against OpenAPI. C connects crew intake, why card, destination confirmation, route and alternatives, override, disconnected status; dispatch map/schematic, scoped incidents and coordination notices. D connects hospital-scoped incoming requests, countdown, accept/reject, staff readiness and minimal authorized pre-alert, arrival/handover acknowledgement. Status is derived from server snapshot and server time, not local optimistic lock; 409/503 refresh and show unconfirmed. No family link in P0. Add accessible large controls and synthetic banner everywhere. Test cross-facility access and payload allowlists at server; do not rely on hidden buttons.

## 5. MS05: lifecycle, recovery and release gate

Write minimal events in state transaction with per-incident sequence. Scope polling/WS subscriptions; duplicate messages safe; gap/reconnect triggers authoritative snapshot, never replays stale commands. On logout/assignment change clear scoped cache. Confirm expiry while disconnected, no false live status. Test arrival separate from hospital acknowledgement, exactly-once handover, audit and proposed synthetic retention (clock advance; clinical payload/cache/log inspection; unresolved backups recorded). Rehearse two competing crews with one bundle, rejected or expired request, fallback offer, crew-confirmed destination, arrival and handover. Record fixture version, test output and observed state; rerun all P0 assertions from fresh setup.

## 6. MS06–07: optional work and final freeze

Only after passing P0 choose one optional increment with an owner and rollback. GraphHopper requires licensed clipped road geometry, benchmark and actual closure test; offline cache requires permitted assets and stale labels; simulation requires independent truth/policy environments and fixed seeds; routine swap requires atomic rollback tests. No real services required. Remove or disable an unstable optional feature and rerun P0. Freeze at hour 16, record exact commit and test outputs, demo fallback, known issues and unvalidated claims.

## 7. Integration checklist by milestone

| Boundary | Producer → consumer | Check |
|---|---|---|
| MS01 | DB/auth → all services | Migrations and synthetic guard; role/ownership scope |
| MS02 | Routing/readiness → ranking → web | DTO, units, timestamps, exclusion codes and deterministic order |
| MS03 | Coordination → event/snapshot | Committed version, expiry, idempotent response and hold status |
| MS04 | API → role UI | Error mapping, no cached/optimistic confirmation, pre-alert isolation |
| MS05 | State → recovery/handover | Consistent watermark, no duplicate consumption, minimization |

See [TASKS](TASKS.md) for granular work. All commands must be validated against actual repository state; this plan is not code.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 03 execution plan; no code or test execution claimed |
