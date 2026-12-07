# PranaRoute — API and event specifications

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Common contract

REST prefix `/api/v1`; JSON; UTC ISO-8601 timestamps, UUIDs, integer versions, explicit null for unknown; minutes for duration and metres for distance. Request and response examples are illustrative DTOs, not deployed endpoints. Use OpenAPI and generated/checked TypeScript types after team freeze. All responses carry `demo_mode: true` and mutation correlation IDs. No raw ORM serialization. Reject unrecognized fields on mutation DTOs, especially direct patient identifiers. Validate finite coordinates/numeric values and allowed enumerations. No clinical details in URL query strings or logs.

Proposed auth: local seeded individual accounts, signed short-lived server session in HttpOnly SameSite cookie, same-origin UI/API via reverse proxy or dev proxy; CSRF token for writes, Origin verification for WS, server role/object authorization on every request. Use password hashing and no shared plaintext secrets in repo. Local HTTP only on loopback; Secure cookies/TLS for staging. Role abbreviations C crew, D dispatch, H hospital, A admin. Crew membership and facility assignment checked per object; role alone is insufficient. Dispatch can see assigned demo operational incidents; hospital clinical stream only for current selected receiving team with active authorized coordination, and through handover as appropriate; alternate offers see minimal metadata. A operates fixture reset/diagnostics, not unrestricted clinical read.

Mutations require `Idempotency-Key` (opaque random key, same for retries) and appropriate `expected_state_version`, `destination_revision`, `expected_request_version` or `expected_hold_version`. Capacity uses `expected_capacity_version`. Missing applicable precondition -> 422; stale -> 409. Duplicate same actor/target/key/body returns stored command result and replay marker; re-fetch current state. HTTP success is not inherently a confirmed hold. Server computes expiry; browser countdown informational.

## 2. Endpoints

| Method/path | Role and scope | Input / precondition | Output / effect |
|---|---|---|---|
| POST /auth/login | public demo | login,password | session and scoped user |
| POST /auth/logout | authenticated | CSRF | clear session |
| GET /auth/me | authenticated | session | actor/role/assignment |
| POST /incidents | C/D | crew_id, location_ref, optional pathway/acuity/fmc | CREATED; 201 |
| GET /incidents | C/D/H | state filter, bounded pagination | scoped list, no clinical bulk |
| GET /incidents/{id} | scoped C/D/H | none | role-specific snapshot, version, sequence |
| POST /incidents/{id}/intake | C | confirmed pathway, acuity, origin, optional vitals, version | recorded clinician inputs |
| POST /incidents/{id}/en-route | C | state version | EN_ROUTE even if unconfirmed |
| GET /hospitals | C/D; H own | filters | capability/status and source timestamps |
| POST /hospitals/{id}/readiness | H own | report ID/version/time/resource/count/status | accepted/ignored/conflict disposition |
| POST /incidents/{id}/rank | C/D | version, location, restriction version | rank snapshot/exclusions; 201 |
| POST /incidents/{id}/destination | C | facility, rank ID optional, revision, state version; optional offer ID | confirmed choice, possibly atomic offer conversion |
| POST /incidents/{id}/requests | C/D authorized | facility, revision, state version, rank ID | PENDING selected/alternate request; 201 |
| GET /requests | H own; C/D scoped | status/pagination | permitted incoming list; pending alternates minimal |
| POST /requests/{id}/accept | H own | request version, destination revision | ACCEPTED_HELD or ACCEPTED_OFFER, or conflict |
| POST /requests/{id}/reject | H own | request version, reason, revision | REJECTED, fallback offer suggested |
| POST /holds/{id}/renew | H own | hold version, latest ETA | updated expiry if valid |
| POST /holds/{id}/release | C or H scoped; D assist policy | hold version, reason | RELEASED, no physical free count decrement |
| POST /incidents/{id}/diversion | C; D assist policy | new destination, revision, reason, safety flag | unconfirmed destination, obsolete coordination closed |
| POST /incidents/{id}/vitals | C | sample_id, observation time, allowlisted synthetic vitals | persisted sample/latest view, dedup |
| POST /incidents/{id}/arrive | C | expected state/destination revision | ARRIVED |
| POST /incidents/{id}/handover | H receiving | version, acknowledgement | HANDED_OVER, accounting status |
| POST /incidents/{id}/cancel | C/D scoped | version, reason | CANCELLED, release/close coordination |
| GET /incidents/{id}/events?after=sequence | C/D authorized | cursor, limit | ordered minimized event pages |
| GET /flood-zones | authenticated | scenario/version | labeled fixture geometry |
| POST /simulation/reset | A isolated only | fixture/scenario ID, explicit confirmation | reset demo state, never production |
| POST /simulation/run | A P1 | seed, policy, scenario | evaluation summary/job reference |
| WS /ws/incidents/{id} | scoped C/D | session, valid Origin | committed invalidations with sequence |

P0 hospital refresh uses scoped list/snapshot polling (or notification without clinical payload). Do not grant hospital full incident event history, which may include earlier facility coordination. H must be re-authorized on each fetch. C/D historic events likewise scoped by assignment and minimized. Extra endpoints (auth, intake, en-route, lists, cancel/reset) are proposed additions to v4 for UI completeness. Dispatch assistance is logged; D cannot independently change selected destination in MVP except explicit documented crew authorization workflow if approved; ordinary destination mutation crew only.

## 3. Example shapes

```json
{
  "expected_state_version": 4,
  "destination_revision": 1,
  "facility_id": "10000000-0000-4000-8000-000000000001",
  "rank_snapshot_id": "20000000-0000-4000-8000-000000000001"
}
```

Selected request creation derives resource bundle from versioned pathway/ranking on server, not client quantities. `expires_at` assigned server-side. Accept input is expected request version and destination revision (current, not guessed). Response example:

```json
{
  "demo_mode": true,
  "request": {"id":"30000000-0000-4000-8000-000000000001","state":"ACCEPTED_HELD","version":2},
  "hold": {"id":"40000000-0000-4000-8000-000000000001","state":"ACTIVE","version":1,"expires_at":"2026-12-07T10:20:00Z","at_risk":false},
  "destination_revision":1,
  "state_version":5,
  "event_sequence":5,
  "replayed":false
}
```

ACCEPTED_OFFER response has hold=null and an offer expiry; no capacity claim. CAPACITY_CONFLICT persisted as terminal request and returned 409. Request expiry while waiting for locks is checked again; late accept returns 409 REQUEST_EXPIRED, never grants capacity. Snapshot includes current server_time, incident state, destination revision, selected facility, request/hold separately, data quality, active risk, route source and last observed/computed timestamps, permitted clinical fields and last event sequence. Effective hold validity computed at read time. For ranked rows: facility_id, route duration/distance/geometry_ref, source, observed_at, quality, p_arrival (admin/explanation only if allowed), door_minutes, success/failure minutes, ett_minutes nullable, fallback_id nullable, status, exclusion_codes, policy/ruleset version. No finite ETT when fallback unresolved.

## 4. Error envelope

```json
{"error":{"code":"CAPACITY_CONFLICT","message":"The requested resource bundle is no longer available.","correlation_id":"demo-correlation","retryable":false},"demo_mode":true}
```

| Status | Codes | Client action |
|---|---|---|
| 401 | UNAUTHENTICATED | sign in, discard scoped cache |
| 403/404 | FORBIDDEN / NOT_FOUND | avoid resource enumeration; no retry |
| 409 | STALE_VERSION, REQUEST_EXPIRED, HOLD_EXPIRED, CAPACITY_CONFLICT, INVALID_TRANSITION, IDEMPOTENCY_MISMATCH | refresh; no blind replay of obsolete commands |
| 422 | INVALID_INPUT, MISSING_PRECONDITION | correct input, no clinical guessing |
| 429 | RATE_LIMITED | bounded retry honoring server delay |
| 503 | DATABASE_UNAVAILABLE, TRANSIENT_FAILURE | status unconfirmed, retry same key only for unknown outcome after reconciling |

Route unavailable is a normal explicit ranking outcome, not fabricated ETA. Persist terminal conflict/timeouts transactionally before returning business 409; rollback only failed partial mutations. A response lost after commit is resolved by idempotency or snapshot.

## 5. Events and recovery

```json
{"type":"hold.created","incident_id":"50000000-0000-4000-8000-000000000001","sequence":5,"state_version":5,"occurred_at":"2026-12-07T10:00:00Z","payload":{"ref":"40000000-0000-4000-8000-000000000001"}}
```

Types: incident.created, intake.confirmed, incident.en_route, ranking.updated, request.created, request.closed, hold.created, hold.updated, hold.expired, hold.revoked, destination.changed, vitals.updated (reference only), incident.arrived, incident.handed_over, incident.cancelled. Event payload is minimal invalidation; no clinical values/tokens. Facility capacity change is scoped invalidation or polling, not an unrestricted incident event. Persist event and outbox in transaction; at-least-once publishing, duplicate delivery acceptable. Client ignores duplicate/older sequence, fetches snapshot on gap and reconnect; snapshot watermark and state read consistently in one transaction. If event history compacted, server returns resync_required; use full snapshot. Polling interval proposed 3–5 seconds while active; tune local load. Heartbeats only transport health, never hold renewal. Scope WS at subscription and before delivery; disconnect on logout/assignment change.

FR-01/05–12, NFR-03/04/07, T06,T08–T14. [DATABASE_SCHEMA](DATABASE_SCHEMA.md) and [DATA_FLOW](DATA_FLOW.md) define transaction/recovery behavior.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
