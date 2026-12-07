# PranaRoute — Constraints and guardrails

**Document version:** 1.0 | **Date:** 2026-12-07 | **Status:** Draft for team review; not implementation evidence

**Controlling source:** [MASTER_PLAN.md](MASTER_PLAN.md), derived from PranaRoute v4. Original presentation is historical where superseded. All clinical and capacity examples are synthetic.

## 15. Constraint register reconciliation and blockers

Claude's 36 constraints (D1–D8, L1–L9, T1–T9, H1–H5, P1–P5) remain traceable to the original v3 PDF. The binding interpretations above supersede conflicting rows: D1/D3 no assumption of a live feed; D2/D8 forecast vs evidence; D4/L6 versioned clinical rules; D5/D6/T1/T2 synthetic traffic/hazards, closures and licensed mapping; D7 emergency affordability preference; L1/L2/H3 clinician authority; L3–L5/L7/L8/L9 no regulatory, privacy, messaging or impact overclaims; T3/T6/T9 server authority and stale-state display; T4 single transactional allocator; T5/T7 event recovery and authorization; T8 local demo; H1/H2/H4/H5 fast, usable, explainable workflow; P1–P5 scope, adapters, freeze, event rules, backup owners.

Open before development: confirm event rules and pre-build permissions, designate critical module owners, choose local supported DB/map versions and validate laptop setup, agree synthetic fixture assumptions and API state machine. Open before optional route/simulation features: map license, GraphHopper routing benchmark, independently seeded truth generation, actual phone testing. Open before any real pilot: hospital and dispatch agreements; verified data source and capacity semantics; clinician sign-off and staff usability testing; medical-device classification; applicable DPDP/privacy and emergency-duty review, responsibility and retention agreements; security assessment and messaging approvals. The current BMC dashboard/API, legal commencement dates, clinical guideline applicability, real traffic licensing and provider approval timelines remain unverified here. The Maharashtra 108 transfer figure in the source is statewide and does not quantify avoidable transfers. No claimed 33% or 50% clinical benefit.

## Operational constraint register

The C identifiers below are new grouped implementation controls, not a reconstruction of the 36 original Claude rows.

| ID | Constraint | Required response |
|---|---|---|
| C01 | No real patient or live dispatch data | Synthetic-only fixtures and accounts |
| C02 | Clinical authority | Never delay transport; no automatic diagnosis or destination changes |
| C03 | Unknown readiness | Distinguish report quality, forecast, offer, hold and actual readiness |
| C04 | Shared resource races | Single PostgreSQL transaction; deterministic locks; no Redis allocation |
| C05 | Capacity loss | At-risk obligations, block new holds, notify and reconcile |
| C06 | Disconnection | Cached timestamped data; snapshot recovery; revalidate commands |
| C07 | Unverified hazard or route | No invented ETA or safe-road guarantee; fixture labels |
| C08 | Licensing | Authorized assets; no public tile bulk-prefetch |
| C09 | Privacy | Role allowlists, no direct identifiers, synthetic retention exercise |
| C10 | Time and staffing | 18-hour timebox, 3–4 people, P0 gate first |
| C11 | Unverified providers | Adapter interfaces; no required external credentials |
| C12 | Legal/clinical validation | No compliance or medical efficacy claims; real pilot blocked |
| C13 | Emergency fairness | Payment/empanelment advisory only |
| C14 | Event rules | Verify pre-build permissions before writing event-prohibited code |

## 8. Security and privacy

Use synthetic vitals and incident identifiers. Do not collect names, phone numbers, Aadhaar, ABHA or actual patient records in MVP. Collect only fields needed by the chosen pathway. Explicit allowlist response serializers for dispatch, crew, ER and optional family views; do not serialize full DB objects. No external AI services receive clinical payloads. TLS for deployed traffic, secure secret management, server-side role and object checks, rate limits, no secrets in source or logs. Demo accounts are not production authentication. Alert previews are generic with no clinical content. Audit records must be minimized and access-controlled; even pseudonymous IDs/times may permit linkage. Do not describe pseudonymization as anonymity.

Proposed synthetic retention exercise: delete incident clinical payloads 24 hours after handover or cancellation (define abandonment and backup handling), remove cached copies and ensure events/logs don't retain clinical fields. Keep only minimal decision/access audit under a reviewed retention rule; real retention and legal obligations are unresolved. Family tracking is later: opaque 128-bit or stronger cryptographic token, stored hashed, scoped read-only, rate-limited, expiry and revocation; share QR/link rather than collect phone numbers. Only destination/ETA/arrival status; no vitals or clinical details. No clinical or legal compliance claims until reviewed.

## Escalation

Proposed rule: any violation of C01–C09 or C12–C14 blocks affected functionality. If uncertain, mark unconfirmed and use the manual workflow; never silently relax the invariant.

## Related documents

- [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md)
- [MASTER_PLAN.md](MASTER_PLAN.md)
- [PROJECT_SCOPE.md](PROJECT_SCOPE.md)
- [REQUIREMENTS.md](REQUIREMENTS.md)
- [FEASIBILITY.md](FEASIBILITY.md)

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial foundation extraction and engineering traceability for team review |
