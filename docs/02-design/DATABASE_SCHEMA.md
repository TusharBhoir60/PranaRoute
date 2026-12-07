# PranaRoute — Database schema and transaction design

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Conventions

Proposed relational design, not executable migration. PostgreSQL UUID PKs; timestamps `timestamptz` UTC; positive integer versions default 1; server-generated timestamps. FK indexed where queried; explicitly restrict deletion of referenced operational records. Synthetic flag mandatory for incident and fixture provenance. Use check constraints for finite/nonnegative numbers, resource count and status; application cross-row invariants are transaction-tested. No real names/phone/Aadhaar/ABHA in clinical records. A demo user login is a separate account identity.

| Table | Key fields and constraints |
|---|---|
| users | id, login unique, password_hash, role (CREW/DISPATCH/HOSPITAL/ADMIN), facility_id nullable FK, active; hospital requires facility |
| crews | id, demo_label unique |
| crew_members | crew_id, user_id unique pair, active |
| facilities | id, fixture_key unique, display_name, lat/lon bounded, stabilization_status, simulated, optional registry_id (null MVP) |
| capabilities | facility_id, service_code, exists_status, staffed_status, equipment_status, operational_status, observed_at, source, version; unique facility/service |
| resource_capacities | facility_id, resource_type, staffed_free_count >=0, operational_status, observed_at, report_id, version; composite PK |
| readiness_reports | id, facility_id, resource_type, source, source_event_id, source_version, observed_at nullable, received_at, reporting_actor, count nullable, operational_status, simulated, disposition, correction_of nullable; unique source identity/event; retain rejected disposition |
| incidents | id, crew_id FK, state, destination_facility_id nullable, destination_revision >=0, state_version, fmc_at nullable, location_ref, simulated, created_at, arrived_at, handed_over_at, cancelled_at |
| clinical_payloads | incident_id PK/FK, pathway_code, acuity_code, age_band optional, optional structured synthetic vitals, observed_at, purge_at nullable |
| rank_snapshots | id, incident_id, destination_revision, input_version_refs JSONB, ruleset_version, policy_version, ranked JSONB, excluded JSONB, computed_at; no direct identifiers/vitals; purge with incident-sensitive payload |
| requests | id, incident_id, facility_id, destination_revision, state, kind (SELECTED/ALTERNATE), bundle JSONB normalized/versioned, expires_at, offer_expires_at nullable, version, reason_code, created_at, responded_at, response_actor |
| holds | id, incident_id, facility_id, request_id unique FK, state, expires_at, version, created_at, ended_at; risk computed from capacity obligations, optional reconciled risk flag |
| hold_allocations | hold_id, facility_id, resource_type, units >0; PK hold/resource; FK to capacity composite key, facility must match hold via composite FK |
| outcomes (P1) | id, observation_key unique, report_id, incident_id, resource_type, observed_readiness nullable, evidence_code, observed_at, conclusive; deduplicate report/outcome pairs |
| reliability (P1) | facility_id, resource_type, horizon_bucket, alpha>0, beta>0, sample_count>=0, version; unique stratum |
| incident_events | incident_id, sequence, event_type, state_version, created_at, minimal payload JSONB; PK incident/sequence |
| outbox | id, incident_id, sequence, created_at, attempts, delivered_at nullable, next_attempt_at; unique event FK; notification only |
| idempotency_records | actor_id, operation, target_key, key, request_hash, result_code, minimal response JSONB, created_at, expires_at; composite unique; no clinical payload/token |
| audit | id, actor_id nullable, action, target_type, target_ref, reason_code, ruleset_version, created_at; minimized, no vitals |

Proposed partial unique indexes: `holds(incident_id) WHERE state='ACTIVE'`, `requests(incident_id) WHERE state='PENDING'`. Expired rows remain indexed until explicitly transitioned under incident lock; allocation ignores expired rows for capacity immediately. Add indexes on holds(facility_id,state,expires_at), requests(facility_id,state,expires_at), reports(facility_id,resource_type,observed_at), outbox(next_attempt_at) for undelivered rows, incidents(crew_id,state), incidents(destination_facility_id,state), clinical_payloads(purge_at). Use composite consistency FKs for request/hold incident and facility if practical; otherwise enforce in locked service and test. Store last incident event sequence (counter) on incidents, allocated only under incident row lock; no global contiguous sequence assumption.

## 2. ER relationships

```mermaid
erDiagram
 FACILITIES ||--o{ CAPABILITIES : describes
 FACILITIES ||--o{ RESOURCE_CAPACITIES : owns
 FACILITIES ||--o{ READINESS_REPORTS : reports
 CREWS ||--o{ INCIDENTS : assigned
 INCIDENTS ||--|| CLINICAL_PAYLOADS : contains
 INCIDENTS ||--o{ RANK_SNAPSHOTS : ranks
 INCIDENTS ||--o{ REQUESTS : requests
 FACILITIES ||--o{ REQUESTS : receives
 REQUESTS ||--o| HOLDS : yields
 HOLDS ||--|{ HOLD_ALLOCATIONS : bundles
 RESOURCE_CAPACITIES ||--o{ HOLD_ALLOCATIONS : allocates
 INCIDENTS ||--o{ INCIDENT_EVENTS : emits
 INCIDENT_EVENTS ||--o| OUTBOX : notifies
```

Clinical payload can be deleted after retention; relationship becomes zero-or-one. An accepted alternate offer uses its own request and is converted only on crew confirmation. A hold corresponds to one request.

## 3. State and transitions

| Entity | Transition | Guard / effect |
|---|---|---|
| Incident | CREATED → EN_ROUTE → ARRIVED → HANDED_OVER | crew/dispatch authority rules; arrival != readiness; handover requires receiving staff confirmation |
| Incident | CREATED/EN_ROUTE/ARRIVED → CANCELLED | authorized actor; reason; close pending request, release active hold, purge schedule |
| Request | PENDING → ACCEPTED_HELD | selected facility and revision current; full bundle commits |
| Request | PENDING → ACCEPTED_OFFER | alternate; no allocation; proposed offer TTL 60s from response |
| Request | PENDING → REJECTED/TIMED_OUT/CANCELLED/CAPACITY_CONFLICT | authorized reject, server expiry, supersession or insufficient units |
| Request | ACCEPTED_OFFER → ACCEPTED_HELD / CANCELLED / TIMED_OUT / CAPACITY_CONFLICT | proposed conversion under crew confirmation, expiry/revision revalidation; no physical guarantee |
| Hold | ACTIVE → CONSUMED/RELEASED/EXPIRED/REVOKED | server time, authorization and state/version; terminal never revives |

Accepted request is historical even if hold later ends. Effective status derives hold and destination separately. Terminal incident blocks new requests. Late accept cannot allocate. Destination revision increments only on selected destination change; state_version increments on incident-affecting committed mutation. Every command checks versions after acquiring lock. A same-destination confirmation is a no-op or idempotent replay, not a new revision.

## 4. Capacity contract and lock order

`free` is current physically unoccupied staffed units INCLUDING held pre-arrival units. `allocatable=max(0,free-sum(units of ACTIVE, unexpired holds))`. Pending requests/offers do not reserve. Closed/unknown current resource never grants new hold. All counts from latest valid confirmed report; timestamp-free, conflict or stale version cannot silently replace authority. New capacity report must follow lock protocol; a decline is not itself proof of zero capacity. Decrease free at actual handover, not when hold starts. An externally reported count that already includes admission must be reconciled, not decremented twice; MVP controlled scenario has one explicit accounting writer.

```text
BEGIN (READ COMMITTED proposed)
  lock incident FOR UPDATE; authorize and check scoped idempotency record
  check current revision, pending request, server time and expiry
  lock request/hold rows; terminalize expired records for this incident
  lock all required capacity rows in sorted (facility_id,resource_type) order
  obtain server clock after blocking locks; recheck deadlines/versions
  compute live allocations using the same timestamp; verify all bundle units
  if insufficient: persist CAPACITY_CONFLICT and event, no allocation
  else: insert hold + allocations; update request, incident version; insert event/outbox/audit
  store minimal command result with idempotency key
COMMIT; only then notify
```

Use `clock_timestamp()` or equivalent database wall clock captured after lock waits, not transaction-start `now()` for expiry. READ COMMITTED uses fresh statements after locks; all hold writers, release, renewal, consumption, expiry and capacity reports obey same capacity lock protocol. Do not acquire another incident lock while holding capacity. For capacity drops lock affected capacity rows, commit count + facility change notification/invalidation, compute authoritative risk via aggregate reads and reconcile affected incidents individually afterward (no reverse lock order). API snapshot derives risk from current capacity, not stale cached flag. Proposed conservative rule: flag every affected active hold of deficient resource until reconciliation; never arbitrarily choose a loser. Facility-level refresh may use scoped poll (no global incident stream). Capacity drop vs acceptance serialized; once free is below obligations, no new holds requiring that resource. No automatic revocation of existing holds.

Idempotency: scope key to actor, operation and target; canonical request hash; duplicate same hash returns original result with `replayed=true` and current snapshot fetched separately (old result is not current truth). Different payload with key gives conflict. Authentication/object authorization precedes replay. Use unique index plus transaction; same incident lock serializes duplicate commands. For non-incident reports use capacity lock and unique source event; for creation use unique idempotency claim in transaction. Retry deadlock/serialization failure boundedly with same key, never retry nontransient business conflict. No Redis authority.

## 5. Expiry, switching, handover

- Request expires at 60s, no transport gating; server expiry used even if sweeper delayed. Initial hold `max(20min, ETA+10min)` capped by approved maximum; if requested duration exceeds cap return unconfirmed/manual, not silently too-short confirmation. Maximum remains open. Renewal hospital-authorized with current version; no GPS heartbeat renewal. Sweeper locks incident then capacity in order, checks fresh server time, terminalizes and writes events; correctness independent of sweep.
- Forced diversion: authorize crew, close obsolete request/offer, release old hold under locks, increment destination revision, allow new unconfirmed destination; no hold required. P1 ordinary swap locks old/new capacity rows sorted, revalidates offer, allocates new bundle and releases old in same transaction. To satisfy unique ACTIVE index, release old row before inserting new within transaction; rollback restores old if allocation fails. At most one active hold.
- Handover: require receiving hospital and ARRIVED, no pending coordination. Valid hold consumes exactly once under capacity locks, decrement confirmed free and mark CONSUMED. If expired/revoked/unconfirmed or free count insufficient, still allow clinical handover record with explicit `UNRECONCILED` accounting status, no fake consumption; authorized hospital records separately reconciled actual occupancy (proposed). Never block real care because of accounting. Define `handover_accounting_status` on incident (NOT_APPLICABLE/CONSUMED/UNRECONCILED/RECONCILED) and audit evidence. P0 demo uses valid hold happy path plus unconfirmed test. Clinical handover timestamp schedules purge at +24h; cancellation likewise; abandonment and backups unresolved.

## 6. Migration plan and test evidence

001 users/crews/facilities/capabilities/capacity/reports; 002 incidents/clinical/rank; 003 requests/holds/allocations and constraints; 004 events/outbox/idempotency/audit; 005 optional outcome/reliability. Separate seeded demo fixture transaction. Test fresh migrations, upgrade path, FK/check rejection, unique active hold, twenty parallel distinct incident acceptances, capacity two, partial bundle, idempotency, expiry while waiting for lock, capacity drop race, handover replay, alternate swap rollback if P1. Run on real PostgreSQL (not SQLite). Purge clinical payload, rank snapshot sensitive fields and cached data; minimal event/audit retention separately reviewed. No immutable-log compliance claims.

FR-03/05–08/11/12; NFR-02/03/07/08; T04–T10,T12,T14. See [API_SPECIFICATIONS](API_SPECIFICATIONS.md), [DATA_FLOW](DATA_FLOW.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
