# PranaRoute — Project overview

**Document version:** 1.0 | **Date:** 2026-12-07 | **Status:** Draft for team review; not implementation evidence

**Controlling source:** [MASTER_PLAN.md](MASTER_PLAN.md), derived from PranaRoute v4. Original presentation is historical where superseded. All clinical and capacity examples are synthetic.

## Identity and purpose

**Team:** Team Crazzy, VCET Vasai; original Singularity 2.0 presentation.

**Problem:** Distance-only routing can miss appropriate staffed receiving capability, and outdated reports, competing demand and poor coordination can cause unnecessary transfers. The presentation cites statewide Maharashtra 108 transfer statistics; these are not proof of avoidable transfers or Mumbai-specific outcomes.

## 1. Product definition

**Title:** Intelligent Emergency Routing, Reliability-Aware Hospital Selection & Hospital-Confirmed Resource Coordination.

**Tagline:** Not the nearest hospital. The right hospital, sooner.

PranaRoute is a logistics and decision-support platform for trained emergency crews and receiving hospitals. It filters clinically suitable destinations, forecasts readiness at arrival, compares expected treatment delays, requests hospital acknowledgement, coordinates staffed resource capacity and supports safe clinician-directed rerouting and pre-arrival communication. It records outcomes for subsequent evaluation and reliability learning.

Primary users: ambulance crew, dispatcher, ER charge nurse/doctor and hospital capacity manager. Admin/demo operator manages synthetic scenarios. Family access is a later optional feature.

The system does not diagnose, prescribe, guarantee a bed or treatment, replace clinical judgement, or delay necessary transport. No real patient data or real ambulance dispatch is permitted in the MVP. Live deployment requires agreements, clinician-approved protocols, legal/security review and regulatory classification.

## Core innovation and change from presentation

| Original concept | Controlling v4 interpretation |
|---|---|
| Nearest ready hospital via ETT | Capability gate then explicit success/failure expected time, forecast at arrival |
| Redis atomic bed lock | Hospital-confirmed PostgreSQL all-or-nothing staffed resource bundle |
| Shadow backup auto-routing | Revalidated alternatives; clinician/crew confirms destination |
| Zero-PII pre-alert | Synthetic data only, minimized role-scoped clinical fields; pseudonymization is not anonymity |
| Flood-safe offline navigation | Fixture route provider first; optional verified routing and permitted cache; no offline live guarantee |
| Family ETA | Later optional, not P0 |

## Success definition

Demonstrate a repeatable, local closed loop from intake to handover, including two crews competing for one bundle and a clinician-confirmed fallback. Show why a farther hospital may rank better. Prove transactional correctness with real PostgreSQL tests; distinguish estimates, offers and confirmed holds. No clinical benefit or regulatory compliance claims.

## Stakeholders and expected value

Crew: explainable alternatives without delaying care. Dispatcher: coordination and exception visibility. ER: scoped requests and advance preparation. Capacity manager: staffed capacity updates. Admin: deterministic demo fixtures and evidence. Potential public/private partnerships are hypotheses only.

## Source provenance

Original presentation slides 2–8 describe the problem, architecture, fallback, feasibility and UI mockups. The v4 plan supersedes the original Redis allocator, fixed 20-minute hold, automatic reroute, broad pathway scope and privacy/impact claims.

## Related documents

- [MASTER_PLAN.md](MASTER_PLAN.md)
- [PROJECT_SCOPE.md](PROJECT_SCOPE.md)
- [REQUIREMENTS.md](REQUIREMENTS.md)
- [CONSTRAINTS.md](CONSTRAINTS.md)
- [FEASIBILITY.md](FEASIBILITY.md)

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial foundation extraction and engineering traceability for team review |
