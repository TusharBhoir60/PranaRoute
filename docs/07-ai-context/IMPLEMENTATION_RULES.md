# PranaRoute — Implementation guardrails for AI agents

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed operational checklist; no code/test evidence.

Authority: [AGENTS](../../AGENTS.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [CODING_STANDARDS](../03-development/CODING_STANDARDS.md). AR identifiers are new checklist identifiers, not replacements for FR/NFR/T IDs. Use exact technical contracts before coding.

## 1. Review checklist

| Rule | Required behavior | Trace / evidence |
|---|---|---|
| AR-01 | Confirm organizer permission, assigned task, dependencies and approved scope; read-only until authorized | DEV-001, MS00 |
| AR-02 | Only synthetic pathway and readiness; no diagnosis, real dispatch or treatment recommendation; crew may proceed unconfirmed | FR-01/05/08, NFR-01; T01/T09/T10 |
| AR-03 | Unknown or unsuitable capability not verified; explicit exclusions and manual/stabilization option | FR-02; T01 |
| AR-04 | Preserve observed/received timestamps; reject stale versions/future implausibility; label unknown/conflict; age+ETA forecast | FR-03, NFR-07; T02 |
| AR-05 | Separate success/failure ETT; deterministic tie; no finite invented backup ETA; explain source and quality | FR-04; T03 |
| AR-06 | PostgreSQL authority; all writers use shared locking; recheck time and revisions after waiting; no Redis allocator | FR-06, NFR-02; T04–07 |
| AR-07 | Bundle all-or-none; positive unit constraints; one active hold and pending request per incident; reconcile expired rows before new hold | FR-06; T04/T05/T06 |
| AR-08 | Idempotency actor/operation/target/key/body; authorization before replay; same key on bounded retries; no second allocation/event | FR-06; T06 |
| AR-09 | Confirm current staffed count under locks; capacity drop flags at-risk obligations; never use forecast to fabricate capacity | FR-06; T07 |
| AR-10 | Server expiry, authorized renew/release, no revival or GPS renewal; exactly-once handover accounting | FR-07/12; T08/T14 |
| AR-11 | Timeout/rejection does not change destination; alternate is offer; forced diversion unconfirmed allowed; optional swap rollback | FR-08/14; T09/T10 |
| AR-12 | Route provenance, closure handling, explicit unavailable; no unauthorized tile caching | FR-09/13; T13 |
| AR-13 | Scoped auth on every object and event, DTO allowlists, minimal alternate offer, CSRF/Origin as approved | FR-10, NFR-03/09; T12 |
| AR-14 | Persist event/outbox/audit atomically; scoped invalidation after commit; recover snapshot on gap/disconnect | FR-11; T11/T14 |
| AR-15 | Disconnected state stale, never a verified live hold; no blind replay of obsolete writes; clear scoped caches on logout | NFR-04; T11/T12 |
| AR-16 | Minimize payloads, no real identifiers, secrets, raw clinical logs; exercise retention including caches | FR-12, NFR-08; T12/T14 |
| AR-17 | Synthetic provenance, independent truth and policy environments; no favorable seed selection, no unsupported clinical claims | FR-14, NFR-10; T15 if built |
| AR-18 | Reproducible local startup, three role screens, accessible states, no driver UI interaction; report timed target only if tested | NFR-05/06; T14 |
| AR-19 | Tests on actual intended environment; document failed/unrun; no weakening tests; P0 gate before P1 | DEV-028, MS05 |
| AR-20 | No unapproved provider calls, production deployment, destructive reset, secrets in commit, or concurrent contract ownership | DEV-001/006, NFR-03/09 |

## 2. Transaction review procedure

For every state-changing service draw a lock/write graph using [DATABASE_SCHEMA](../02-design/DATABASE_SCHEMA.md). Check incident lock and deterministic resource ordering; capacity writer must not reverse incident/resource ordering. No network call inside locks. Use database server time checked after lock acquisition; no browser time authority. Validate request's current destination revision, pending state and expiry. Count only active unconsumed unexpired units. Reject entire bundle if any unavailable. Persist business-terminal conflict/timeouts when contract specifies; roll back partial work; do not accidentally raise an exception that loses a required terminal transition. Insert hold allocations, update state and minimal event/outbox within one transaction. Publish only committed data. Handle lost response via same idempotency key plus refresh; stale commands need revalidation, not blind retry. Review duplicate/late/wrong actor/rollback/concurrent report cases independently.

Read/return snapshots at a consistent version and sequence watermark. WebSocket delivery is invalidation not truth. Reject unauthorized replay even if a cached command exists. Hospital receives own current authorized request only; no earlier facility event history. For a capacity drop, mark affected obligations at risk and reconcile; do not silently revoke or claim capacity guaranteed. For unconfirmed handover accounting follow reviewed contract and flag reconciliation rather than decrement invented units.

## 3. Failure-state obligations

| Failure | Must show / do | Never do |
|---|---|---|
| DB unavailable | 503 / unconfirmed, reconcile later | grant via cache |
| stale revision or expired request | 409 / refresh, request new authorization | replay as new hold automatically |
| insufficient resource | terminal capacity conflict, alternative offer | partial hold |
| missing suitability / backup | exclusion, unresolved risk, manual coordination | guessed diagnosis or finite ETT |
| unknown flood passability / no route | unavailable and manual coordination | fake ETA or claim safe road |
| WS/connection lost | stale timestamp, poll/reconnect snapshot | assert cached live hold |
| auth loss | clear scoped cache, reauthenticate | disclose via fallback endpoint |
| optional provider unavailable | fixture with explicit provenance or unavailable | silently switch to unlabeled data |

## 4. Code and validation rules

Use typed Pydantic and TypeScript DTOs with explicit nullable/enum fields; reject unexpected mutation keys. Keep backend routing, services and repositories separated as defined in [FOLDER_STRUCTURE](../03-development/FOLDER_STRUCTURE.md). Pure forecast functions and deterministic clock fixtures; real PostgreSQL independent connections for races; no sleeps as proof of concurrency. Include boundary and negative tests, not just success. No extra stack services for P0. Follow reviewed migration and rollback plan; no unapproved dependencies or schema changes. Ensure generated API types match reviewed OpenAPI. Verify role-scoped UI, but never rely on hidden buttons for auth. Keep browser countdown advisory, avoid optimistic hold confirmations. Tests use a disposable DB and sanitized outputs.

## 5. Stop-release triggers

Any duplicate/partial hold, expired revival, lost confirmed accounting, cross-scope disclosure, unauthorized auto-switch, unmarked simulated result, fabricated routing, or failed/unrun required gate blocks a full P0 success claim. Record issue and affected DEV/T IDs, prioritize fix or explicitly report incomplete demo. Cut P1, not safety assertions. If no repo/tests exist, say NOT_RUN rather than inventing progress.

Revision 1.0: twenty review rules and failure matrix; exact approved contracts supersede checklist shorthand.
