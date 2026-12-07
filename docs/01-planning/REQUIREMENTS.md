# PranaRoute — Requirements specification

**Document version:** 1.0 | **Date:** 2026-12-07 | **Status:** Draft for team review; not implementation evidence

**Controlling source:** [MASTER_PLAN.md](MASTER_PLAN.md), derived from PranaRoute v4. Original presentation is historical where superseded. All clinical and capacity examples are synthetic.

## Requirement register

IDs below are new documentation identifiers mapped to v4 sections. All requirements are planned, not implemented. P0/P1/P2 follow v4.

| ID | Priority | Requirement | Acceptance mapping | v4 section |
|---|---|---|---|---|
| FR-01 | P0 | Intake and clinician-entered suspected STEMI pathway; optional vitals; stabilization/manual option | T01,T14 | 3 |
| FR-02 | P0 | Capability gate excludes unknown or unsuitable as verified; show reasons | T01 | 3 |
| FR-03 | P0 | Readiness source, timestamps, conflict handling, forecast at arrival and quality labels | T02 | 4 |
| FR-04 | P0 | ETT success/failure ranking, deterministic tie-break and why card; unresolved backup risk explicit | T03 | 5 |
| FR-05 | P0 | Crew destination confirmation and authenticated 60-second request; no transport delay | T06,T09 | 3,6 |
| FR-06 | P0 | Atomic PostgreSQL bundle allocation, capacity checks and idempotency; no partial holds | T04–T07 | 6 |
| FR-07 | P0 | Expiry, authorized renewal/release and single consumption at handover | T08,T14 | 6 |
| FR-08 | P0 | Rejection, timeout, safety diversion and crew-authorized fallback | T09,T10 | 6 |
| FR-09 | P0 | Deterministic route fixtures, explicit unavailable/manual fallback and provenance | T13 | 7 |
| FR-10 | P0 | Role-scoped pre-alert and crew/dispatch/ER screens | T12,T14 | 8,10 |
| FR-11 | P0 | Persisted events, snapshot recovery and polling fallback | T11,T14 | 7 |
| FR-12 | P0 | Arrival and handover separate; audit and retention handling | T08,T14 | 3,8 |
| FR-13 | P1 | GraphHopper closure demo; cached route and offline banner | T11,T13 | 7,12 |
| FR-14 | P1 | Routine atomic swap and optional reliability learning/simulation | T10,T15 | 4,6,11 |
| FR-15 | P2 | Family tracker and external integrations, additional pathways | Future validation | 8,12 |

## Non-functional requirements

| ID | Requirement | Verification |
|---|---|---|
| NFR-01 | Clinician authority; never gate necessary transport on software | T01, T09, T10 |
| NFR-02 | Single authoritative transaction; fail closed for new holds on database failure | T04–T08; failure injection |
| NFR-03 | Server role and object authorization; allowlisted payloads; synthetic data only | T12; payload inspection |
| NFR-04 | Explicit stale state; no false confirmed hold on disconnect | T11 |
| NFR-05 | Local Docker Compose; deterministic fixtures and repeatable demo | T14 |
| NFR-06 | Target intake under 20 seconds, no driver interaction while driving; large controls | Timed synthetic usability rehearsal; target unverified |
| NFR-07 | UTC timestamps, source observation separate from receipt; versioned state | T02,T06,T07 |
| NFR-08 | Minimized audit and proposed 24h post-handover/cancellation clinical purge | Retention test including cache/log review; backup policy unresolved |
| NFR-09 | TLS for deployed traffic, secret management, rate limits | Configuration/security review before deployment |
| NFR-10 | Explicit synthetic labeling and explainable ranking | T03,T13,T14 |

## 13. Required acceptance tests

| ID | Test / expected behavior |
|---|---|
| T01 | Ineligible or unknown capability never represented as verified suitable; no eligible -> manual/stabilization pathway |
| T02 | Old-open and old-full predictions converge toward prior; age+ETA used; missing/conflict labeled |
| T03 | Known ETT example and break-even; failure branch no double counting; no backup -> unresolved risk |
| T04 | Twenty concurrent attempts for one bundle on real PostgreSQL -> exactly one successful active hold |
| T05 | Capacity two -> two holds; missing one bundle resource -> no partial allocation |
| T06 | Duplicate accept/retry -> same result, one hold/event; late or wrong revision -> no allocation |
| T07 | Capacity update races with allocation -> serialized result; a subsequent external drop flags obligations at risk |
| T08 | Expired hold cannot renew; unauthorized release/renew fails; handover consumes exactly once |
| T09 | Timeout/reject -> next request/offer; vehicle destination unchanged until crew decision |
| T10 | Failed alternate swap rolls back; safety diversion permitted without software hold |
| T11 | Disconnect/reconnect -> cached stale state then authoritative snapshot; no false live hold |
| T12 | Hospital A cannot read or accept Hospital B request; other incident/role denied; no direct identifiers in payloads |
| T13 | Routing closure/no route -> explicit unavailable/manual fallback; fixtures labeled |
| T14 | Complete intake-to-handover sequence works locally, including event sequence recovery and audit |
| T15 | If learning/simulator built: outcome deduplication, inconclusive exclusion, no hidden truth leakage, reproducible seeds |

P0 release gate: T01–T09, T11–T12 (at least snapshot/poll recovery), T14 pass. T10 forced diversion must pass; atomic routine swap test applies if implemented. T13 applies to fixture routing at minimum; full GraphHopper test only if enabled. No production release is implied by passing demo tests.

## Detailed behavior and contracts

The controlling algorithm, transactions, state machines and interface contracts remain in MASTER_PLAN.md sections 4–9. Freeze schemas before parallel implementation. No numerical targets beyond the baseline are implied.

## Related documents

- [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md)
- [MASTER_PLAN.md](MASTER_PLAN.md)
- [PROJECT_SCOPE.md](PROJECT_SCOPE.md)
- [CONSTRAINTS.md](CONSTRAINTS.md)
- [FEASIBILITY.md](FEASIBILITY.md)

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial foundation extraction and engineering traceability for team review |
