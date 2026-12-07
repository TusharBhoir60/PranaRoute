# PranaRoute — Risk register and escalation

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed quality specification; no implementation or test execution claimed.

**Basis:** [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [ROADMAP](../03-development/ROADMAP.md), [SECURITY](../../SECURITY.md). Proposed risk IDs, ratings and owner lanes; not measured probabilities or assigned people. All risks initially OPEN pending evidence.

## 1. Assessment convention

Likelihood (L) and impact (I) are planning estimates from 1 (low) to 3 (high); score=L×I. Scores 6–9 high, 3–4 medium, 1–2 low. Any clinical-safety, privacy, authorization or capacity-integrity failure blocks affected functionality regardless of numerical score. Owners A backend/data, B algorithms/fixtures, C crew/dispatch UI, D hospital/integration/QA; all slots need team confirmation. Risk status OPEN, MITIGATING, VERIFIED_CONTROL, ACCEPTED_DEMO_LIMITATION, BLOCKED; controls only verified by recorded evidence. Real deployment risk is not accepted through this register.

## 2. Register

| ID | Risk / trigger | L×I | Control and contingency | Owner / evidence |
|---|---|---|---|---|
| R-01 | Concurrent accepts double allocate / partial bundle | 3×3=9 | PostgreSQL sole authority, incident and sorted resource locks, all-or-nothing transaction; block allocator on test failure | A/D; C04 T04–07 |
| R-02 | Expiry race or lost response creates phantom confirmation | 3×3=9 | Server clock after lock waits, idempotency and current snapshot, no late renew or replay resurrection | A; T06/T08/T11 |
| R-03 | Capacity falls below existing commitments | 2×3=6 | At-risk projection, block new grants, scoped reconciliation; never automatically promise available units | A/B; C05 T07 |
| R-04 | Stale/conflicting data shown as verified ready | 3×3=9 | Separate age/source/forecast from acceptance, refresh and flag unknown, no false freshness | B/C; C03 T02 |
| R-05 | Clinical suitability or automatic routing mistaken for treatment | 2×3=6 | One synthetic pathway, crew authority, exclude unverified capability, manual/stabilization option, no delay | B/C; C02 T01/T09/T10 |
| R-06 | Unknown hazard or routing failure yields false safe ETA | 2×3=6 | Fixture first, explicit unavailable, verified closure test, manual coordination | B; C07 T13 |
| R-07 | Disconnect or event loss shows false live hold | 3×3=9 | Stale banner/time, snapshot and poll, notification only, no expired replay | C/D; C06 T11 |
| R-08 | Cross-facility/crew disclosure or forged mutation | 2×3=6 | Role+object authorization, session/CSRF/origin checks, scoped DTOs; stop demo exposure if breached | A/D; C09 T12 |
| R-09 | Real identifiers, secrets or synthetic clinical payload exposed in logs/AI tools | 2×3=6 | Synthetic-only schema, allowlists, sanitized evidence, secret hygiene; contain and investigate suspected exposure | All; C01/C09 NFR-03/08/09 |
| R-10 | Incorrect handover accounting or repeated consumption | 2×3=6 | Consume once transactionally, unreconciled exception, audit; no invented resource decrement | A/D; T08/T14 |
| R-11 | Environment setup or DB migration fails on demo laptop | 2×3=6 | Pin dependencies, isolated fresh setup and seed, local backup walkthrough | A/D; NFR-05 T14 |
| R-12 | Optional route provider/API credentials unavailable | 3×2=6 | P0 fixture provider, no external credentials; disable P1 | B; C11 T13 |
| R-13 | Map asset license or offline tile policy violated | 2×2=4 | Use local schematic, permitted assets, attribution, no bulk public tile cache | B/C; C08 |
| R-14 | Contract drift during parallel agent edits | 3×2=6 | Single contract owner, freeze DTOs, migration and event review, parity tests | A/D; DEV-006 |
| R-15 | 18-hour timebox / staffing shortage | 3×3=9 | P0 gate first, cut optional features, freeze hour 16; report incomplete if needed | All; C10 MS05/MS07 |
| R-16 | Prohibited pre-event build | 2×3=6 | Confirm organizer rules before implementation; planning-only if allowed | All; C14 DEV-001 |
| R-17 | Simulation bias or hidden truth leakage | 2×2=4 | Independent policy occupancy, held-out seeds, no cherry-pick, report uncertainty and failures | B; T15 if enabled |
| R-18 | Unsupported efficacy/compliance claims | 2×3=6 | Label all synthetic, no mortality/transfer benefit or DPDP compliance claims; real pilot blocked | All; C12 NFR-10 |
| R-19 | Unclear retention/abandonment/backup policy | 2×3=6 | Synthetic 24h exercise, no real data, document unresolved policy, minimize audit and caches | D/A; NFR-08 DEV-027 |
| R-20 | UI confusion, payment bias, unsafe driver interaction | 2×3=6 | Distinct status labels, large controls, advisory payment only, no driver interaction while driving | C/D; C02/C13 NFR-06 |
| R-21 | Destructive reset against wrong DB | 2×3=6 | Isolated demo/test guard, admin confirmation, refuse non-demo; never reset persistent state without authorization | A/D; DEV-005/027 |
| R-22 | Hold maximum or renewal/reconciliation policy unresolved | 2×3=6 | Approve finite cap and authority/semantics before allocator freeze; use unconfirmed/manual if not resolved | A/all; T08/T10 |

## 3. Escalation and cut line

Stop affected functionality for any invariant violation, preserve sanitized evidence, inform module owner and reviewer, mark corresponding DEV and T case BLOCKED/FAIL, and record corrective action. Do not disable validation, auth or concurrency guards for demo. If optional feature creates risk, remove it and rerun P0. A backup recording may show prior successful synthetic run only if honestly labeled. If P0 cannot pass, demo status remains incomplete.

Before MS01: R-16 organizer clearance, owner slots, tooling/version review, synthetic fixtures and state machine decisions. Before MS03: R-22 cap/authority/accounting, common writer locks and review. Before MS05: resolve safety/privacy/integrity controls, document retention boundaries, rehearse local fallback. Before MS07: inspect remaining open items and final commit test results. Only non-safety demo limitations may be accepted by designated reviewer with rationale and scope; no real-pilot acceptance.

## 4. Update record

```text
Risk ID / status / owner / review date:
Observed trigger and evidence:
Affected requirements / tasks / tests:
Mitigation and residual risk:
Block / accept limited demo / disable feature:
Reviewer and follow-up:
```

See [VALIDATION_PLAN](VALIDATION_PLAN.md) for evidence boundaries and [ACCEPTANCE_CRITERIA](ACCEPTANCE_CRITERIA.md) for gates.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 05 quality documentation; review before use |
