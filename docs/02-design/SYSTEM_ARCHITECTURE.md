# PranaRoute — System architecture

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Architectural boundaries

One local-first modular monolith, one responsive web app, one authoritative PostgreSQL database. Scope is a synthetic suspected-STEMI logistics pathway only. Do not revive the Redis allocator, automatic redirection or family tracker from the original slides. FR-01–FR-12 are P0; FR-13/14 are conditional; FR-15 is future.

```mermaid
flowchart LR
  C[Crew] --> W[React role pages]
  D[Dispatch] --> W
  H[Hospital] --> W
  A[Demo admin] --> W
  W -->|REST and scoped WS| API[FastAPI API and auth]
  API --> S[Incident and coordination services]
  API --> R[Ranking and readiness services]
  R --> P[RoutingProvider]
  P --> F[Deterministic fixture routes]
  P -. P1 .-> G[GraphHopper]
  S --> DB[(PostgreSQL)]
  R --> DB
  API --> DB
  DB --> O[Committed event outbox]
  O --> N[Notification publisher]
  N --> API
  N -. optional .-> Redis[(Redis pub/sub)]
  W -. P1 essential cache .-> IDB[IndexedDB]
```

| Layer | Owns | Must not own |
|---|---|---|
| UI | Presentation, draft inputs, connection status | Clinical inference, capacity truth |
| API | Validation, role/object authorization, error mapping | Independent business mutations |
| Services | State transitions, ranking, transaction boundaries | Direct network calls inside resource transactions |
| Repository | SQL queries, lock ordering, persistence | UI decisions, separate commits within service transaction |
| Providers | Versioned route/feed adapters | Authority over incident or holds |
| Database | Capacity, incidents, requests, holds, versions, event history | External clinical truth guarantees |
| Notifications | Best-effort delivery of committed changes | Allocation or authorization bypass |

## 2. Design decisions (proposed ADR identifiers)

| ID | Decision | Reason / rejected alternative |
|---|---|---|
| ADR-01 | Modular monolith | 18-hour timebox; microservices add failure modes |
| ADR-02 | PostgreSQL transactions and row locks | All-or-nothing bundles; Redis TTL locks cannot be second authority |
| ADR-03 | Fixture-first routing | Repeatable tests without API credentials; GraphHopper optional |
| ADR-04 | REST mutations, event notifications and snapshot recovery | WS delivery is not truth; polling works without Redis |
| ADR-05 | Separate destination, incident, request and hold state | No candidate, offer or cached record is a confirmed hold |
| ADR-06 | Versioned, explainable heuristic ranking | No opaque ML or autonomous medical diagnosis |
| ADR-07 | Seeded scoped accounts and explicit allowlists | Avoid global broadcasts and cross-hospital disclosure |
| ADR-08 | Local schematic first | Map data/license/provider availability cannot block P0 |
| ADR-09 | Per-incident event sequencing and scoped hospital snapshot refresh | Proposed simple recovery model; avoids exposing other facilities' event history |

## 3. Runtime and transaction design

Compose services: web, backend, postgres; optional redis and graphhopper profiles only after core pass. Run one backend process initially, with bounded connection pool and one sweeper/publisher loop. Do not claim multi-worker support without cross-process delivery tests. Keep database internal; expose web and API to localhost by default. Migrations run as a separate one-shot task before readiness succeeds. Restart does not reset demo data. Scenario reset is explicit and admin-only in an isolated demo environment.

Read endpoints use scoped queries. Ranking gathers a consistent versioned input snapshot, computes outside locks, and stores only if incident revision is still current. A stale rank is evidence, not a reservation; request/accept revalidates. Mutation service owns the transaction; lock incident first, relevant requests/holds then capacity rows sorted `(facility_id, resource_type)`; no HTTP calls under these locks. Capacity-only writers lock capacity rows and do not acquire incident locks in the same transaction. Derive at-risk state directly from capacity and active obligations, then reconcile incident notifications in separate transactions. This proposed protocol avoids resource→incident deadlock cycles; see database design for limitations.

## 4. Degradation matrix

| Failure | Required behavior |
|---|---|
| PostgreSQL unavailable | 503, no confirmed new hold or mutation; UI state unverified; manual coordination |
| Redis unavailable | Continue database-backed REST and poll; no loss of allocation authority |
| WS interrupted | Mark connection stale; re-fetch scoped snapshot and resume/poll |
| Route unavailable | Explicit unavailable, no guessed ETA; manual coordination |
| Feed stale/conflicting | Quality warning and verification; no invented staffed capacity |
| Hospital declines/times out | Offer revalidated alternate, no automatic vehicle destination change |
| Capacity drops below holds | Show at-risk obligations; block new allocation for affected bundle; reconcile |
| App offline | Never renew/accept on cached truth; P1 cache route/draft only |

## 5. Observability and security

Structured logs: correlation ID, action, duration, status, opaque actor/reference where needed, no vitals or tokens. Separate liveness (process) and readiness (migration/database); optional-provider failure degrades feature rather than P0 health. Track request age, conflict count, active obligations, outbox lag, polling errors and test results. No health metrics containing clinical content. Local demo network only; TLS and security review needed before hosted access. Scope all subscriptions and snapshots on server; revoke on assignment/destination changes.

## 6. Verification

FR-06/11, NFR-02/03/04/05; C01–C09. T04–T08 database concurrency; T11 recovery; T12 authorization; T14 full workflow. No ADR is proof of execution. Team must review event rules, schema and lock protocol before freezing contracts.

Related: [MODULE_SPECIFICATIONS](MODULE_SPECIFICATIONS.md), [DATABASE_SCHEMA](DATABASE_SCHEMA.md), [API_SPECIFICATIONS](API_SPECIFICATIONS.md), [DATA_FLOW](DATA_FLOW.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
