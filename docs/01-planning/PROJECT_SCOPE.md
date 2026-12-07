# PranaRoute — Project scope

**Document version:** 1.0 | **Date:** 2026-12-07 | **Status:** Draft for team review; not implementation evidence

**Controlling source:** [MASTER_PLAN.md](MASTER_PLAN.md), derived from PranaRoute v4. Original presentation is historical where superseded. All clinical and capacity examples are synthetic.

## 12. Strict 18-hour build scope

**P0 must deliver:** fixture dataset and local app, capability/stabilization gate, arrival forecast and ETT explanations, 60-second request lifecycle, transactional resource allocation with capacity/version checks, rejection/timeout/diversion fallback and crew confirmation, three operational screens, minimal role-scoped pre-alerts, event/snapshot updates, concurrent allocation and workflow tests. Use deterministic route fixtures first. No external provider credentials required.

**P1 if P0 passes:** GraphHopper real road routing with one simulated closure; simple cached route/offline banner; CLI replay and sensitivity analysis; outcome-based reliability learning; routine atomic swap; optional simulator UI. Aim for a useful CLI comparator if time permits but never sacrifice correct coordination to build charts.

**P2 later:** full licensed offline maps, native vehicle location, actual hospital/108/FHIR/OHC CARE/WhatsApp/IVR/SMS integrations, family tracker, multilingual voice, other clinical pathways, interfacility transfers, mass-casualty management, multi-city/cloud production and commercial pilots. Business model from the original deck is a hypothesis, not a validated pricing plan.

| Hours | Deliverable / gate |
|---|---|
| 0–2 | Confirm event rules; shared repo, ADRs, AGENTS.md, Docker Compose, fixtures, API contracts, DB migrations |
| 2–5 | Capability/forecast/ETT and ranking tests; frontend builds mock screens in parallel |
| 5–8 | Transactional bundle hold and request lifecycle; concurrency/late accept tests |
| 8–12 | Three role screens integrated; simulated route, fallback, pre-alert and auth tests |
| 12–14 | Event recovery, handover, privacy and full demo rehearsal; P0 gate |
| 14–16 | Only passing-core enhancements; choose route/flood or replay first based on available skills |
| 16–18 | Freeze features; run tests, fix blockers, capture demo backup and evidence |

Four-person allocation: A backend/data/transaction primary, D backup; B ranking/fixtures/routing/simulation, A backup; C crew/dispatch UI, D backup; D ER UI, integration/testing/demo, C backup. With 3 people drop simulator UI and full routing first. Do not prepare prohibited pre-built code before event; confirm organizer rules.

## 3. User workflow and clinical authority

1. Dispatcher creates an incident or pre-fills a draft. Crew confirms a clinician-entered syndrome, acuity and location. Vitals are optional for initial routing. Target input under 20 seconds; driver does not operate UI while driving.
2. Crew may select a clinician-directed stabilization pathway. The system offers known stabilization-capable facilities and alerts dispatch; it does not independently infer instability or choose a treatment protocol.
3. Capture a versioned snapshot of facility capabilities, operational status, readiness source/age, resource demand, routes and assumptions. Separate service existence, staffing and equipment status. Unknown is not a verified yes.
4. Filter eligible definitive-care destinations; show excluded/unconfirmed facilities and reasons. Payment/empanelment and family preference are advisory, never an emergency exclusion. If no definitive-care candidate qualifies, show an explicitly labeled stabilization/manual coordination pathway, not an empty or fabricated recommendation.
5. Rank eligible hospitals, show primary plus up to two alternatives, and explain the result. A candidate is not a reservation.
6. Crew confirms destination; necessary care and travel proceed without waiting. Send a time-limited hospital request in parallel. Hospital staff accept or decline through an authenticated one-tap interface. Silence after 60 seconds closes the request and triggers a fallback offer/request if permitted by crew workflow.
7. Acceptance for the current selected destination atomically allocates staffed capacity, if still available. If capacity changed, show acceptance unsuccessful, not a confirmed hold. Pre-alerts are available only to the authorized receiving team.
8. During transport, keep ETA, readiness and hold status updated. Suggest changes; crew confirms destination. Any safety-critical change bypasses routine rerouting thresholds. When disconnected, display last known route and confirmation timestamp, not a verified live hold.
9. Record arrival and hospital acknowledgement separately; collect readiness outcome only when evidence supports it. Handover finalizes resource accounting, closes the incident and schedules retention actions.

Clinical rules: versioned rules file with owner, status and sign-off metadata. MVP demonstrates one suspected-STEMI logistics pathway using invented staffed cath lab/receiving resources; it is not a validated STEMI treatment algorithm. Stroke, trauma, pediatrics and obstetrics remain future pathways. No automated diagnosis or vital-sign based triage.

## Scope acceptance and exclusions

P0 is the minimum release; optional work cannot displace it. The system is a synthetic logistics demonstration, not a medical device claim or actual emergency service. No real patient records, actual dispatch, automatic diagnosis, autonomous diversion, payment-based clinical exclusion or guaranteed treatment. Clinical rules are illustrative and require external approval before any real pilot. Completion means evidence for the release gate in REQUIREMENTS.md, not merely rendered screens.

## Scope change control

Proposed process: document any scope change with its rationale, owner, test impact and team approval before changing contracts. Preserve all safety invariants. Freeze features at hour 16. If time is short, remove P1/P2 first.

## Related documents

- [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md)
- [MASTER_PLAN.md](MASTER_PLAN.md)
- [REQUIREMENTS.md](REQUIREMENTS.md)
- [CONSTRAINTS.md](CONSTRAINTS.md)
- [FEASIBILITY.md](FEASIBILITY.md)

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial foundation extraction and engineering traceability for team review |
