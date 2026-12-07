# PranaRoute — Acceptance criteria and release gates

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed quality specification; no implementation or test execution claimed.

**Authority:** [REQUIREMENTS](../01-planning/REQUIREMENTS.md), v4 §13 and [ROADMAP](../03-development/ROADMAP.md). IDs T01–T15 unchanged; subcases and operational gates below are proposed elaborations. All initial statuses NOT_RUN. No observed implementation results.

## 1. Functional acceptance matrix

| Test | Priority / trace | Given / when | Pass condition (persisted evidence where applicable) |
|---|---|---|---|
| T01 | P0 FR-01/02 NFR-01 | False or unknown service/staff/equipment; no suitable definitive candidate | Never verified suitable; excluded reason displayed; explicit stabilization/manual pathway, no auto-diagnosis or transport gate |
| T02 | P0 FR-03 NFR-07 | Old open/full, ETA, missing timestamp, conflict and stale version | With proposed pi=.5, p0=.95/.05, r=1 and 45-minute half-life, age 30 + ETA 15 yields .725/.275; both approach .5; invalid inputs rejected; missing/conflict visibly unknown; no stale report overwrites confirmed count |
| T03 | P0 FR-04 NFR-10 | A/B fixture; p=0/1, tie, missing backup | ETT A=34.25, B=21.25 for equivalent 45-minute failure penalty; break-even 12.5; at 10 minutes A=18.5/B=19.5; branch times not double-counted; tie ETT/travel/ID; absent backup gives null ETT/unresolved risk |
| T04 | P0 FR-06 NFR-02 | 20 simultaneous distinct incident accepts, one resource bundle, real PostgreSQL | Exactly one active hold and complete bundle, one success event; no other hold or partial allocation, free count unchanged |
| T05 | P0 FR-06 | Capacity two; then one required resource absent | Exactly two successful holds in first case; no partial hold in second; counts and unique constraints verified |
| T06 | P0 FR-05/06 NFR-07 | Repeat accept key, changed payload with same key, late and wrong revision | Same original result for valid replay and one hold/event; mismatch conflicts; expired/superseded request no allocation; expiry rechecked after lock waits |
| T07 | P0 FR-06 NFR-02 | Capacity writer competes with accept; confirmed capacity later falls below obligations | Valid serialized outcome, no grant against unavailable units; existing affected commitments flagged at risk, new holds blocked; scoped alert or poll updates |
| T08 | P0 FR-07/12 | Expired hold, foreign actor, duplicate handover | No revival; unauthorized renew/release denied; valid hold consumed and free decremented exactly once; unconfirmed handover recorded as unreconciled, no fictitious consumption |
| T09 | P0 FR-05/08 NFR-01 | Selected request rejected or expires at server 60s | Revalidated next offer/request or manual escalation; alternate accept is conditional only; original destination remains until crew decision; transport proceeds independently |
| T10a | P0 FR-08 | Safety-critical diversion with obsolete/unavailable commitment | Crew can switch immediately unconfirmed, close obsolete coordination and increment destination revision; no required hold or routine cooldown |
| T10b | P1 FR-14 | Optional ordinary atomic swap; alternate lost capacity | Failed conversion rolls back; old still-valid hold retained; successful swap yields one active hold with revised destination; never two guarantees |
| T11a | P0 FR-11 NFR-04 | Disconnect, duplicates/gap, stale hold, reconnect via snapshot/poll | Visible stale status and timestamp, no live guarantee; authoritative current view recovered and commands revalidated |
| T11b | P1 FR-13 | Optional permitted app-shell/route caching | Last known route labeled, no offline live rerouting or blind acceptance replay; cache isolation and purge checks |
| T12 | P0 FR-10 NFR-03 | Other hospital/crew, unauthenticated actor, alternate offer, role-specific views | Foreign reads/writes denied, no mutation, no clinical bulk/events or direct patient identifiers; minimal alternate metadata, authorization on replay/reconnect |
| T13a | P0 FR-09 NFR-10 | Fixture closure and missing route | Correct restriction version; route unavailable/manual fallback, no fabricated ETA; fixture provenance visible |
| T13b | P1 FR-13 | Optional GraphHopper with validated test graph | Confirmed closure avoided or unavailable; route metadata and benchmark recorded; authorized map assets |
| T14 | P0 FR-01–12 NFR-05 | Fresh local environment, dispatcher/crew/hospital journey | Intake, rank, select, request, response, transport, fallback, arrival and handover; persistent state after refresh; scoped pre-alert, event recovery and minimal audit |
| T15 | P1 FR-14 | Optional reliability/simulator | Deduplicated verified outcomes, inconclusive excluded; independent per-policy occupancy, same exogenous seeds, no hidden truth leakage; reproducible metrics |

T10a/b, T11a/b and T13a/b are local subcase labels, not replacements for v4 IDs. For T02/T03 numeric assertions use a documented floating-point tolerance (proposed absolute 1e-9 for pure formula fixtures). The ETT examples do not establish clinical efficacy.

## 2. Non-functional verification

| Requirement | Gate evidence | Initial result |
|---|---|---|
| NFR-01 | T01/T09/T10a, crew authority and no transport blocking | NOT_RUN |
| NFR-02 | T04–08 real DB + database loss/rollback failure injection | NOT_RUN |
| NFR-03 | T12 plus serializer, CSRF, session, log and WebSocket inspection | NOT_RUN |
| NFR-04 | T11a; stale and reconnected display checked | NOT_RUN |
| NFR-05 | Clean Docker Compose startup and deterministic seed/rehearsal | NOT_RUN |
| NFR-06 | Timed synthetic crew intake target under 20 seconds; large controls/no driver use; report sample and misses, no clinical claim | NOT_RUN |
| NFR-07 | UTC/source observation vs received time; version/expiry tests | NOT_RUN |
| NFR-08 | Synthetic 24h retention exercise, cache/audit/log inspection; unresolved abandonment/backup policy explicitly documented | NOT_RUN |
| NFR-09 | Secret/rate-limit review; TLS and secure cookie settings if deployed; local HTTP exception only isolated demo | NOT_RUN |
| NFR-10 | Demo banner and provenance/why card on every operational view; T03/T13/T14 | NOT_RUN |

## 3. Release decision

**MS05 / DEV-028 P0 gate:** T01–T09, T10a, T11a, T12, T13a, T14 must PASS. Review all NFRs; safety, privacy, capacity integrity, no-false-confirmation and reproducible local operation cannot be waived. Record usability target misses explicitly and agree any non-safety limitations. No organizer permission means no coding. No optional feature work before P0 gate.

**MS06 optional gate:** relevant T10b/T11b/T13b/T15 if enabled; rerun P0 regression. Disable a failing optional feature and retest P0 rather than advertise it as working. NOT_APPLICABLE permitted only for optional scope not built; explain why.

**MS07 / DEV-033 final gate:** feature freeze at hour 16, rerun P0 on final commit, review security/risk register, capture reproducible local demo and honest backup. P0 failures/unrun tests => report incomplete; recording is backup only, not live proof. No clinical, regulatory or production acceptance follows from these gates.

## 4. Sign-off template

```text
Candidate commit / fixture / rule version:
P0 cases passed / failed / blocked / unrun:
Optional enabled cases and results:
NFR evidence and unresolved risks:
Decision: PASS_DEMO | BLOCKED | INCOMPLETE
Reviewer (technical / UI / safety-scope):
Evidence locations and follow-up:
```

Reviewers are owner slots until confirmed. See [TESTING_STRATEGY](TESTING_STRATEGY.md) and [VALIDATION_PLAN](VALIDATION_PLAN.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 05 quality documentation; review before use |
