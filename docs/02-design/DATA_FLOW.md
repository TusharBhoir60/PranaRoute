# PranaRoute — Data flow, lifecycle and recovery

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Core sequence (P0)

```mermaid
sequenceDiagram
 participant C as Crew/Dispatch
 participant A as FastAPI
 participant DB as PostgreSQL
 participant H as Hospital
 C->>A: Create + confirm synthetic incident
 A->>DB: Commit incident + event
 C->>A: Rank using fixture routes
 A->>DB: Read inputs; persist versioned ranking
 A-->>C: Ranked candidates, explanations, exclusions
 C->>A: Confirm destination + request
 A->>DB: Commit selected destination and PENDING request
 A-->>C: Unconfirmed, transport may proceed
 H->>A: Scoped request poll
 A-->>H: Assigned request and permitted pre-alert
 H->>A: Accept with request version + key
 A->>DB: Lock incident, capacity; check bundle and expiry
 alt All units available
 DB-->>A: Committed hold and event
 A-->>H: ACCEPTED_HELD
 else Conflict or expiry
 DB-->>A: Committed closed request, no hold
 A-->>H: Conflict or expired
 end
 C->>A: Poll / refresh after event
 A-->>C: Authoritative coordination snapshot
 C->>A: Record arrival
 H->>A: Acknowledge handover
 A->>DB: Consume valid hold once + audit + purge schedule
```

Separate timestamps: source observed, server received, rank computed, request created/expires/responded, hold expiry, arrival, handover. All UTC. Server clock determines expiry. Location/vitals use synthetic values; UI input not authoritative state until acknowledged.

## 2. Data flow register

| Flow | Producer → consumer | Payload / persistence | Guard |
|---|---|---|---|
| DF01 | seed → DB | facilities, capabilities, counts, routes, scenarios | synthetic provenance, isolated reset |
| DF02 | crew/dispatch → incidents | crew, origin, pathway, acuity, optional FMC/vitals | scoped roles, no identifiers, version |
| DF03 | staff → readiness | count, status, source observation/receipt, event/version | own facility; stale/conflict flagged |
| DF04 | rank service → crew/dispatch | snapshots, ETT, route and exclusions | no direct allocation, versioned |
| DF05 | crew → selected destination | facility/revision/reason | no auto redirection |
| DF06 | request service → hospital | request ID, expiry, minimal scope; selected pre-alert | receiving team only |
| DF07 | hospital → coordination | accept/decline, expected version | atomic capacity transaction |
| DF08 | committed events → subscribers | sequence, type, minimal reference | scoped invalidation, no vitals |
| DF09 | crew → receiving hospital | structured synthetic vitals and ETA via authorized snapshot | optional, timestamps and dedup |
| DF10 | diversion → crew/dispatch/ER | reason, new revision, release and next request | crew authority and revalidation |
| DF11 | crew/hospital → handover | distinct arrival/acknowledgement and accounting | consume once, unresolved explicitly |
| DF12 | retention job → DB/cache | delete clinical data due for purge | minimized audit, no clinical values in logs |

## 3. Timeout and fallback

```mermaid
flowchart TD
 P[PENDING request] --> Q{Server expiry or decline?}
 Q -->|Yes| X[Close request]
 X --> R[Revalidate alternate]
 R -->|Available| O[Request conditional offer]
 R -->|None| M[Manual coordination]
 O --> H{Alternate accepts?}
 H -->|No| M
 H -->|Yes| F[ACCEPTED_OFFER no hold]
 F --> C{Crew confirms and allocation passes?}
 C -->|Yes| S[Destination revision + new hold]
 C -->|No| M
 Q -->|No| A[Await response while transport continues]
```

A response to an alternate is not allocation. An offer can expire and must be validated at selection. A forced diversion may immediately change destination unconfirmed; close superseded requests, release old hold, notify hospital, request anew. On routine P1 swap retain valid old hold until atomic new allocation succeeds; rollback leaves old unchanged. Safety override does not require waiting for software or typing a lengthy reason. No automatic driving instructions.

## 4. Event recovery and consistency

Event sequence per incident increments under incident lock. Snapshot read state and sequence in same consistent database view. C/D fetch snapshot, subscribe, fetch events after watermark or re-fetch snapshot to cover subscription race. Each event is invalidation, not authoritative patch. Ignore duplicates, on gap re-fetch. WS reconnect uses snapshot first; polling fallback 3–5s proposed while active, back off on failure. H uses facility-scoped list/poll; hospital A never receives B's clinical data or full previous incident events. Revoked assignment invalidates queries and subscriptions. Capacity drop can be observed via current derived risk even if incident notification delayed. Outbox at-least-once, publish only after commit, retry boundedly with diagnostics; no user-visible hold before commit. Redis outage cannot stop REST truth.

## 5. Offline behavior (minimum P0 + optional P1)

P0: network lost → stale/unverified status, disable accept/renew without connection, show manual coordination and last fetched timestamp in memory; no claim of live hold. Reconnect → authentication then authoritative snapshot. P1: cache app shell and licensed local route geometry; store essential synthetic drafts and pending vitals only in IndexedDB with unique sample IDs/time; bounded queue and purge. Do not store tokens or full clinical snapshots in persistent cache. Reconcile queued samples after checking assignment/incident still active; expired/conflicting destination/accept commands require user confirmation, never blind replay. No offline path computation or guaranteed GPS continuity. Clear caches on logout, handover/purge, account switch; handle stale cache even if device offline by local expiry. Use synthetic simulated vehicle playback first.

## 6. Handover and retention

Arrival event does not prove readiness. Receiving hospital confirms handover separately; consume only a valid hold with accounting available, otherwise record UNRECONCILED and human follow-up (proposed). Close outstanding offers/requests, release invalid obligations, schedule clinical purge +24h. Cancellation same retention trigger. Clinical payload and sensitive rank content deleted from database and caches; audit/event rows minimal from outset; retention/backup/abandonment policy remains review item. No family stream in MVP. FR-05–12, NFR-03/04/07/08, T08–T14. See [API_SPECIFICATIONS](API_SPECIFICATIONS.md), [DATABASE_SCHEMA](DATABASE_SCHEMA.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
