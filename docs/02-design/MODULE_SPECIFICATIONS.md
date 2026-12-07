# PranaRoute — Module specifications

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Ownership and dependency order

Proposed paths under `backend/app/` and `apps/web/src/`; no files implemented. Public service interfaces are domain methods, not additional network services. Service code may call repositories and typed adapters; repositories never call services. P0 modules first.

| ID | Module / priority | Responsibilities and outputs | Owner slot | Tests |
|---|---|---|---|---|
| M01 | core/auth P0 | Config, clock, seeded users, scoped auth, typed errors | A | T12 |
| M02 | models/repositories P0 | Migrations, constraints, lock order, transaction helper | A | T04–08 |
| M03 | services/incidents P0 | Intake, crew confirmation, arrival, handover, revision | A | T01,T14 |
| M04 | services/readiness P0 | Source normalization, observed time/version, quality, conflict flags | B | T02,T07 |
| M05 | services/ranking P0 | Capability gate, arrival forecast, ETT, rank snapshot, explanation | B | T01–03 |
| M06 | adapters/routing P0 | Fixture route geometry, closure snapshot; GraphHopper P1 | B | T13 |
| M07 | services/coordination P0 | Request, accept/reject, offer, timeout, bundle allocation, renew/release | A | T04–09 |
| M08 | services/diversion P0 | Revalidate alternatives, crew override, forced diversion; routine swap P1 | A | T09–10 |
| M09 | events/ P0 | Transactional event rows, scoped snapshots, publisher and recovery | D | T11,T12,T14 |
| M10 | schemas/privacy P0 | Role-specific payloads, synthetic vitals, purge and audit | D | T12,T14 |
| M11 | web/features/crew P0 | Intake, why card, status, alternatives, override | C | T01,T09,T11,T14 |
| M12 | web/features/dispatch P0 | Incidents, map, explanations, fallback alerts | C | T09,T13,T14 |
| M13 | web/features/hospital P0 | Own requests, accept/decline, readiness pulse, pre-alert | D | T06,T12,T14 |
| M14 | data/ and demo admin P0 | Validated fixtures, explicit reset, deterministic clock control for tests | B | T13,T14 |
| M15 | simulation/ P1 | Independent truth, policy comparison, outcomes and reliability | B | T15 |
| M16 | web/offline P1 | Licensed route cache, drafts, reconnect reconciliation | C | T11 |

A/B/C/D are role slots, not assigned people. D backs A, A backs B, D/C back each other. With three developers drop P1 first.

## 2. Service-level interfaces (proposed signatures)

```text
create_incident(actor, IntakeCommand) -> IncidentView
confirm_destination(actor, incident_id, DestinationCommand) -> IncidentView
rank_incident(actor, incident_id, RankCommand) -> RankSnapshot
record_readiness(actor, facility_id, ReportCommand) -> ReadinessView
route(origin_ref, destination_ref, restriction_snapshot) -> RouteResult
create_request(actor, incident_id, RequestCommand) -> RequestView
accept_request(actor, request_id, VersionedCommand) -> CoordinationResult
reject_request(actor, request_id, RejectCommand) -> CoordinationResult
renew_hold(actor, hold_id, RenewCommand) -> HoldView
release_hold(actor, hold_id, ReleaseCommand) -> HoldView
divert(actor, incident_id, DiversionCommand) -> IncidentView
arrive(actor, incident_id, VersionedCommand) -> IncidentView
handover(actor, incident_id, HandoverCommand) -> IncidentView
get_snapshot(actor, incident_id) -> ScopedSnapshot
```

Each mutation accepts an authenticated actor, expected revision/version where applicable and idempotency key. Services return typed DTOs, not ORM entities. Use injected clock in unit tests and database server time in authoritative expiry checks. Routing is called outside coordination transactions. Externally supplied reports pass source authorization, version checks and validation before changing authoritative capacity. Forecasting is pure and never writes capacity.

## 3. Core workflows per module

**M03:** Draft created by dispatcher, assigned crew confirms clinician-entered pathway and destination; EN_ROUTE allowed without hold. Arrival records observation only. Handover hospital actor validates destination, finalizes resource use once; cancellation releases holds and closes pending request. No automated diagnosis.

**M04/M05:** Snapshot facility/service/staff/equipment, relevant operational status, age, source and routes. Gate on known suitability; use separately labeled quality and forecast; rank finite ETTs only; produce reasons for exclusions/unresolved fallback. See algorithm design.

**M07/M08:** Request PENDING has 60s window, one per incident. Accept for selected destination tries atomic allocation; alternate returns conditional OFFER. Late acceptance, stale version, unauthorized role, missing bundle unit all fail safely. Timeout/reject triggers recommendation of next revalidated candidate; crew selection remains distinct. Forced safety diversion may proceed unconfirmed and release/cancel obsolete coordination. No second active hold.

**M09/M10:** Mutations commit minimal event + audit alongside state; poll/snapshot recovery; publisher sends invalidation, not raw clinical state. Hospital sees only current assigned receiving request/incident; offer recipients see minimized request metadata, not clinical stream. Purge clinical records and caches per retention exercise. Never serialize DB rows wholesale.

## 4. Integration order

M01+M02+M14 → M03/M04/M06 → M05 and frozen mocks for web → M07/M08 → M09/M10 → M11–M13 integration → T01–T14 gate. P1 only afterward. Every module handoff lists changed paths, migration impact, interfaces, tests executed, known limitations and rollback. No shared contract change without review.

See [DATABASE_SCHEMA](DATABASE_SCHEMA.md), [API_SPECIFICATIONS](API_SPECIFICATIONS.md), [ALGORITHM_DESIGN](ALGORITHM_DESIGN.md), [UI_UX_SPECIFICATIONS](UI_UX_SPECIFICATIONS.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
