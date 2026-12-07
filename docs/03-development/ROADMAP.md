# PranaRoute — 18-hour development roadmap

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed execution specification; not implementation evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md) (v4), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md). Batch 01–02 technical contracts control behavior. Execution IDs, branch names, task estimates and commands below are proposed team conventions. Synthetic demonstration only; check organizer pre-build permissions before implementation.

## 1. Milestones and gates

Timeboxes follow v4 §12; elapsed hours are relative to permitted coding start. All status values initially NOT_STARTED; no named owners assigned. MS IDs below are new planning identifiers, distinct from M01–M16 module IDs.

| Milestone | Hours | Scope and owner lane | Exit evidence |
|---|---|---|---|
| MS00 | Before start | A–D: permissions, owner assignment, local tooling and decisions | Organizer permission recorded; no prohibited build |
| MS01 | 0–2 | A: scaffold, Compose, migrations/auth; B: fixtures; C/D: frozen mocks | Fresh schema migration, seed validation, startup and contract smoke; no external credentials |
| MS02 | 2–5 | B: readiness, capability, routing, ETT; A: incident commands; C/D: mock screens | T01–03, T13 fixture assertions; deterministic explanation; intake can proceed unconfirmed |
| MS03 | 5–8 | A: coordination/holds/diversion; D: outbox/auth integration; B: capacity reporting | T04–08 real PostgreSQL, T09 timeout/reject and T10 forced diversion service tests; rollback verified |
| MS04 | 8–12 | C/D: integrate three role screens; A/B: fix contract gaps | Crew→request→ER response→fallback; T12 access checks; no fake hold on API errors |
| MS05 | 12–14 | All: lifecycle, events, retention exercise, full rehearsal | T01–09, T10 forced, T11 snapshot/poll, T12–14 all pass; review NFRs; P0 release gate |
| MS06 | 14–16 | Optional only after MS05; choose a narrow route/offline or simulation increment | Relevant T10/T11/T13/T15 extension; repeat P0 regression; abandon if unstable |
| MS07 | 16–18 | All: freeze, rerun, evidence, local walkthrough backup | Clean startup, reproducible demo, results and limitations recorded; no feature expansion |

## 2. Critical path and parallelism

```mermaid
flowchart TD
 A[MS00 Permissions] --> B[MS01 Foundations and contracts]
 B --> C[MS02 Ranking and fixture tests]
 B --> D[Role UI mocks]
 B --> E[Incident and coordination services]
 C --> F[MS03 Allocation and diversion gates]
 E --> F
 F --> G[MS04 Integrate role screens]
 D --> G
 G --> H[MS05 P0 acceptance]
 H --> I{P0 passes?}
 I -->|Yes and time remains| J[MS06 Optional narrow increment]
 I -->|No| K[Fix P0 or report incomplete]
 J --> L[MS07 Freeze and rehearsal]
 K --> L
```

Shared database migrations and API/event types have one designated owner; lane teams consume frozen contracts and raise explicit change requests. Route fixtures unblock UI and ranking independently of GraphHopper.

## 3. Scope cut line

P0 includes the three operational screens, capability/stabilization gate, forecast/ETT, request/offer/hold, capacity loss, forced diversion, role-scoped pre-alerts, handover, persisted events and recovery, local fixture routing, audit and required tests. P1 may add GraphHopper with validated closure, permitted route cache, CLI comparator, reliability learning, routine atomic swap or simulator UI. P2 family tracker, additional clinical pathways and real integrations excluded. If behind schedule, remove P1 in full, reduce decorative UI, preserve explicit states and safety assertions. Use polling as approved fallback; do not claim WebSocket delivery proven if untested.

## 4. Acceptance and freeze

T01–T09, T11–T12 and T14 per v4; T10 forced diversion and T13 fixture/no-route behavior also required. T10 routine swap, full GraphHopper and T15 apply only when those features are enabled. A blocked, failed or unrun P0 test is not a pass. At hour 16 freeze features; only reviewed blocker fixes, regression reruns, evidence and demo packaging. Local rehearsal with disconnected network is the fallback; never represent a recorded run as live. See [TASKS](TASKS.md) and [IMPLEMENTATION_PLAN](IMPLEMENTATION_PLAN.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 03 execution plan; no code or test execution claimed |
