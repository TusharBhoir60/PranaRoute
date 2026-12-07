# PranaRoute — Post-MVP roadmap and expansion boundaries

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Initial tracking baseline; application implementation unverified.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md). Synthetic demonstration only. Tracking conventions and new identifiers are proposed for team review.

## 1. Scope governance

This is a backlog of possible extensions, not committed delivery dates, funded pilots, clinical guidance or verified technical feasibility. v4 §12 and [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md) define the cut line. P0 must work first. P1 is conditional within the 18-hour timebox; P2 is deferred beyond the hackathon. All new features must preserve clinician authority, resource consistency, scoped privacy and synthetic/demo boundaries until independently approved for real use.

## 2. Conditional P1 backlog

| ID | Capability | Existing task / module | Entry and exit gates |
|---|---|---|---|
| FUT-01 | GraphHopper on clipped Mumbai road extract; simulated closure | DEV-029 / M06 | MS05 pass; authorized map assets, provider benchmark, closure/unavailable test T13 |
| FUT-02 | Permitted cached route geometry and offline banner | DEV-030 / M16 | MS05 pass; no public tile bulk-prefetch; T11 stale-state and reconnect checks |
| FUT-03 | CLI replay, policy comparisons and sensitivity | DEV-031 / M15 | MS05 pass; independent scenario state, held-out seeds, honest metrics, T15 |
| FUT-04 | Verified-outcome reliability learning | DEV-031 / M15 | Deduplicate observations, exclude inconclusive outcomes, selection-bias disclosure, T15 |
| FUT-05 | Routine atomic alternate switch | DEV-032 / M08 | MS05 pass; retain valid old hold if new bundle fails; T10 atomic swap |
| FUT-06 | Optional simulator interface | M15; no standalone DEV task assigned | Core/CLI works; scope review and reproducible scenarios; no effect on operational permissions |

Prefer one narrow increment to multiple partially working features. Forced diversion, snapshot/poll recovery and fixture routing already belong to P0; do not reclassify them as optional. Stop P1 development at freeze, disable incomplete functionality and rerun required regression tests.

## 3. P2 expansion backlog

| ID | Area | Possible future outcome | Preconditions and risks |
|---|---|---|---|
| FUT-07 | Full licensed offline maps and device GPS | Authorized navigation assets and location integration | License, phone testing, battery/privacy review; no claim of continuous offline live rerouting |
| FUT-08 | Real hospital readiness adapters | Authenticated staff pulses and validated facility feeds | Agreements, timestamp and count semantics, quality monitoring, reconciliation |
| FUT-09 | Real 108/private dispatch interoperability | Authorized incident and acknowledgement adapters | Dispatch agreements, protocol review, operational ownership and downtime procedures |
| FUT-10 | FHIR/OHC CARE and external messaging | Standards-based, minimized communication | Actual schema/licensing review, provider approval, consent/legal basis, secure integration |
| FUT-11 | Family tracker | Scoped read-only destination/ETA/arrival link | Privacy/consent, token hashing, expiry, revocation, rate limits; no vitals or identifiers |
| FUT-12 | Marathi/Hindi and accessible voice | Localized role interface | Clinical terminology review, user testing, driver distraction mitigation |
| FUT-13 | Additional clinical pathways | Stroke, trauma, pediatric, obstetric logistics | Clinician-approved rules per pathway, resource definition, escalation and validation; no automated diagnosis |
| FUT-14 | Interfacility transfer and mass-casualty coordination | Distinct authorized workflows | Separate operational protocols and concurrency/fairness review; not simple reuse of routine hold rules |
| FUT-15 | Multi-city and production hosting | City-specific validated configuration and reliability | Data/license verification, availability/security architecture, disaster recovery and monitoring |
| FUT-16 | Commercial and institutional pilots | Test business hypothesis with actual partners | Procurement, governance, regulatory classification, contracts and budget validation; no guaranteed revenue or benefit |

FUT IDs are new backlog references, not replacement task IDs. No P2 implementation is authorized by this document. Existing FR-15 is future scope; any new requirements and clinical pathways require formal review and test expansion.

## 4. Real-pilot readiness gates (not satisfied)

- Clinical: approved pathway rules, authority and override, training, usability and safety evaluation with qualified stakeholders. A synthetic ETT estimate is not clinical efficacy evidence.
- Operational: verified hospital and dispatch agreements, staffing and resource accounting contract, escalation, reconciliation, downtime and responsibility boundaries.
- Legal/regulatory: qualified review of applicable DPDP/privacy and emergency obligations, medical-device classification and retention; no claim of current compliance.
- Security: production authentication and authorization, TLS, secret handling, audit controls, independent security assessment, incident response and backup/recovery exercises.
- Data/evaluation: authorized live feeds, provenance, calibration and outcome verification; independently designed evaluation with appropriate governance. Do not reuse unsupported 33% or 50% outcome claims from the initial deck.
- Release: approved deployment, monitoring, support and rollback plan, formal go/no-go decision. Until then the system is a synthetic logistics demo only.

## 5. Future feature intake template

```text
FUT ID / problem / stakeholders:
Requested scope / excluded scope / clinical authority:
Dependencies / external approvals / license:
Safety, security, data and operational impact:
Proposed FR/NFR/C/ADR changes and test IDs:
Effort and priority (estimate, not promise):
Acceptance evidence and rollback:
Reviewer / status / target milestone (if approved):
```

Promote a future feature to TASKS only with reviewed scope, owner, dependency ordering and measurable acceptance. Record rationale in DECISIONS and update risk register and tests. Avoid promising pilots, financial viability or patient outcomes without external validation.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 06 tracking baseline |
