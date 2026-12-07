# PranaRoute — Engineering task backlog

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed execution specification; not implementation evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md) (v4), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md). Batch 01–02 technical contracts control behavior. Execution IDs, branch names, task estimates and commands below are proposed team conventions. Synthetic demonstration only; check organizer pre-build permissions before implementation.

## 1. Tracking convention

Every row is NOT_STARTED (not verified against an implementation repository). DEV identifiers are new. Dependencies list task IDs without the DEV- prefix for compactness. Owner slots follow M01–M16; assignments must be confirmed. Tests refer to Batch 01 T01–T15 and their conditions. Status choices: NOT_STARTED, READY, IN_PROGRESS, BLOCKED, IN_REVIEW, DONE. Update only with evidence; do not treat time estimates as completion. MS00 is the prerequisite for all coding.

| ID | MS / slot | Module / requirements | Depends on | Deliverable and acceptance evidence |
|---|---|---|---|---|
| DEV-001 | 00/all | C10,C14 | — | Record organizer rules, owner slots and unresolved decisions; authorization before coding |
| DEV-002 | 01/A | M01,NFR-05 | 001 | Repo, pinned dependencies, Compose and configuration; fresh isolated startup |
| DEV-003 | 01/A | M02,FR-06,NFR-02 | 002 | Alembic schema, FK/check/unique indexes, transaction helper; clean migrate |
| DEV-004 | 01/A | M01,NFR-03 | 002,003 | Demo login, role/object checks and session logout; cross-scope denial T12 |
| DEV-005 | 01/B | M14,FR-09 | 003 | Eight synthetic facilities, two crews and deterministic scenarios; validated and repeatable seed T13/T14 |
| DEV-006 | 01/A+D | M01,M09,M10 | 002 | Freeze REST DTO/error/event contract and mock examples; review frontend/backend schema parity |
| DEV-007 | 02/C | M11,M12,FR-10 | 006 | Mock crew/dispatch pages; visibly mock, accessible input and override |
| DEV-008 | 02/D | M13,FR-10 | 006 | Mock hospital queue, offer/hold and pre-alert views; scope and expiry states |
| DEV-009 | 02/A | M03,FR-01/05 | 003,004,006 | Incident/draft, clinician-entered intake, revision, unconfirmed EN_ROUTE; T01/T14 |
| DEV-010 | 02/B | M06,FR-09 | 005,006 | Fixture provider geometry/version/closure and unavailable; T13 |
| DEV-011 | 02/B | M04,FR-03 | 003,005 | Report observation/receipt, source/version checks, quality and conflicts; T02; coordinate writer locking with DEV-016 |
| DEV-012 | 02/B | M05,FR-02 | 005,009,010 | Capability filter and excluded reasons; manual/stabilization fallback T01 |
| DEV-013 | 02/B | M05,FR-03/04 | 011,012 | Arrival forecast and success/failure ETT with deterministic ties; T02/T03 |
| DEV-014 | 02/B | M05,FR-04 | 013,006 | Persist rank snapshot/why card, provenance and unresolved fallback; T03 |
| DEV-015 | 03/A | M07,FR-05/06 | 003,004,009,014 | Selected/alternate request creation, server 60s expiry, revisions; T06/T09 |
| DEV-016 | 03/A+B | M02,M04,M07,FR-06 | 011,015 | Capacity writers and allocation share sorted locks; active obligation calculation, risk; T04/T05/T07 |
| DEV-017 | 03/A | M07,FR-06 | 016 | Atomic selected acceptance, alternate offer, idempotency/retry, rollback; T04–T07 with real PostgreSQL |
| DEV-018 | 03/A | M07,FR-07 | 017 | Renew/release/expiry, no revival, sweep correctness independent of timing; T08 |
| DEV-019 | 03/A | M08,FR-08 | 015,017,018 | Timeout/reject/fallback offer, forced diversion, no auto-switch; T09/T10 forced |
| DEV-020 | 03/D | M09,FR-11 | 003,006,009 | Per-incident sequencing + outbox/audit transaction helper; wire into all state-changing services before gate; T11/T14 |
| DEV-021 | 04/A+D | M10,FR-10,NFR-03 | 004,009,017,020 | Role allowlists, authorized vitals and receiving pre-alert; T12 incl. offer privacy |
| DEV-022 | 04/C | M11,FR-01/04/05/08/10 | 007,014,019,021 | Live API crew flow, why card, status, override; T01/T09/T14 |
| DEV-023 | 04/C | M12,FR-08/09/10 | 007,014,019,021 | Dispatch scoped map/alerts, no auto-destination; T09/T13/T14 |
| DEV-024 | 04/D | M13,FR-05/06/10 | 008,017,018,021 | Hospital live request/accept/decline/readiness/pre-alert; T06/T12/T14 |
| DEV-025 | 05/A | M03,M07,FR-07/12 | 018,019,020,021 | Arrival and authorized handover/cancellation; exactly-once consumption; T08/T14 |
| DEV-026 | 05/D+C | M09,FR-11,NFR-04 | 020,022,023,024 | Scoped snapshot and polling/WS notification recovery; duplicates/gaps/reconnect T11/T12 |
| DEV-027 | 05/D | M10,FR-12,NFR-08 | 021,025,026 | Retention exercise, cache clearing, audit/log minimization and review outstanding backup policy |
| DEV-028 | 05/all | FR-01–12,NFR-01–10 | 022,023,024,025,026,027 | Full local workflow and P0 gate T01–09, forced T10, T11–14; evidence |
| DEV-029 | 06/B | M06,FR-13 P1 | 028 | Optional GraphHopper clipped map and closure benchmark; T13; authorized assets |
| DEV-030 | 06/C | M16,FR-13 P1 | 028 | Optional offline cache and stale state; T11, no false live hold |
| DEV-031 | 06/B | M15,FR-14 P1 | 028 | Optional comparator/learning, independent seeds and outcomes; T15 |
| DEV-032 | 06/A | M08,FR-14 P1 | 028 | Optional routine swap retains old hold on failure; T10 atomic swap |
| DEV-033 | 07/all | NFR-05/10 | 028 | Freeze, regression, reproducible demo and honest limitations; repeat T14 |

DEV-028 gate requires all applicable P0 tasks, including DEV-020 integrated with coordination. DEV-033 does not require optional tasks; if enabled, their tests must pass or feature be disabled and P0 rerun. No P2 tasks authorized in event scope.

## 2. Critical test execution work packets

| Packet | Test IDs | Essential evidence |
|---|---|---|
| TP-01 | T01–03 | Pure deterministic fixtures, expected values, exclusion/unknown and no-backup assertions |
| TP-02 | T04–07 | Real PostgreSQL independent connections, synchronized competing requests, post-commit counts and event checks; expiry after lock wait |
| TP-03 | T08–10 | Time-controlled expiry, permission denial, consumption once, fallback offers and destination revision unchanged; forced diversion allowed |
| TP-04 | T11–12 | Disconnect/gap/resnapshot, denied facility reads and writes, scoped payload inspection |
| TP-05 | T13–14 | Closure/no-route result and local integrated journey with persistent state after refresh |
| TP-06 | T15 | If optional: outcome dedup, no hidden truth leakage, fixed seeds and comparable policies |

## 3. Per-task update template

```text
DEV-ID / status / owner / backup:
Dependencies and blocker:
Branch / commit / changed paths:
FR/NFR/M/T references:
Acceptance check / actual outcome / evidence:
Tests commands / exit codes / environment:
Remaining limitations / next action:
```

See [ROADMAP](ROADMAP.md) for gates and [DEVELOPMENT_GUIDE](DEVELOPMENT_GUIDE.md) for ready/done definitions. A partial task can be merged only if safe and explicitly labeled incomplete; it cannot satisfy an acceptance gate.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 03 execution plan; no code or test execution claimed |
