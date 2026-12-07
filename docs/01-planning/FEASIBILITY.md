# PranaRoute — Feasibility and viability

**Document version:** 1.0 | **Date:** 2026-12-07 | **Status:** Draft for team review; not implementation evidence

**Controlling source:** [MASTER_PLAN.md](MASTER_PLAN.md), derived from PranaRoute v4. Original presentation is historical where superseded. All clinical and capacity examples are synthetic.

## Assessment

A local synthetic prototype is a plausible 18-hour target for 3–4 developers, conditional on environment readiness, skill availability and disciplined scope. This is an engineering assessment, not a verified schedule or test result. No external hospital integration is required for P0.

| Component | Feasibility approach | Evidence still required |
|---|---|---|
| Ranking | Deterministic fixture routes and versioned rules | Known examples and T01–T03 |
| Resource allocation | Real PostgreSQL transactions | Concurrent tests T04–T08 |
| Role screens | One responsive app with frozen contracts | Integrated workflow and authorization |
| Events | Persisted sequence + polling fallback | Disconnect/recovery tests |
| Routing | Fixture provider first | Closure/unavailable case; optional GraphHopper benchmark |
| Offline | Limited cached data, optional P1 | Actual device/browser test |
| External integrations | Deferred P2 | Agreements, permissions, credentials, semantics |

## 2. Architecture decisions (binding for implementation)

| Concern | Hybrid decision |
|---|---|
| Backend | FastAPI modular monolith; Pydantic schemas; SQLAlchemy and Alembic |
| Web | React 18, TypeScript, Vite, Tailwind; one responsive application with role-specific pages |
| State management | TanStack Query for server state; local React state initially; Zustand only if needed |
| Maps | MapLibre for permitted local vector maps; simple local GeoJSON schematic fallback |
| Authoritative state | PostgreSQL for incidents, requests, capacities, resource holds, readiness history, outcomes and event outbox; PostGIS for geo queries if needed |
| Redis | Optional cache/pub-sub transport, never a second authority for capacity or request state |
| Routing | RoutingProvider interface; deterministic fixture provider first; GraphHopper flexible mode on clipped Mumbai OSM extract if validated in time |
| Live delivery | HTTP API plus WebSockets; persisted event sequence and snapshot recovery; polling fallback |
| Offline | Cache app shell and permitted local route geometry; IndexedDB only for essential draft/sync data; explicit disconnected status |
| Authentication | Seeded individual demo accounts scoped to crew, dispatch, hospital/facility and admin; backend enforces object-level permissions |
| Deployment | Docker Compose local-first; optional cloud staging only after local tests pass |
| Testing | Pytest against real PostgreSQL for concurrency; Vitest/Playwright where time permits |

Use one authoritative database transaction for all resource allocation and incident state changes. Redis may relay committed events but cannot grant holds. This replaces Claude's Redis allocator with our transactional option while retaining Claude's all-or-nothing resource bundles. If Redis is unavailable, polling still retrieves correct state. If PostgreSQL is unavailable, no new confirmed hold is issued.

Adapters: dispatch, hospital feed, messaging, routing, traffic and flood input. Use synthetic implementations by default and versioned contracts; future real adapters must pass validation, authorization and licensing gates. A local map or GraphHopper may use real road geometry; capacity, clinical data, traffic/flood events and response timings remain simulated. Every screen displays demo mode.

## 11. Evaluation and demonstration

Create eight invented/synthetic facility profiles (or real geographic points explicitly marked as simulated readiness), one clinician-entered suspected STEMI pathway, two competing ambulances, primary/alternate routes, one simulated closure, timeouts and synthetic vitals. Seed deterministic fixtures. Do not assert actual hospital availability or capability. Run the same hidden environment across policies, with independently generated readiness state transitions and delayed/noisy observed reports. Policy actions affect their own resource occupancy; share exogenous event streams and random seeds, not another policy's resulting state.

Five comparison policies: (1) nearest regardless of capability, explicitly an unsafe historical comparator never offered to crew; (2) nearest capable; (3) nearest capable with confirmed readiness using the same handshake and capacity rules as the hybrid; (4) PranaRoute ETT with optional deadline-first ablation; (5) perfect-information oracle using the same resource/safety constraints. Call oracle an idealized benchmark unless it truly optimizes the same objective. Use policy 3 to isolate the incremental value of prediction. Evaluate ranking separately from coordination where feasible. Do not tune and evaluate on the same random seeds. Test concurrent episodes separately from single journeys.

Target 1,000 synthetic incidents, eight facilities, 30 min report interval, 10% report error as a seeded hypothesis, sensitivity 0–30%, multiple pulse/penalty regimes. Report median, p90 and mean time-to-treatment for completed cases, unresolved/failed cases separately, deadline completion rate with explicit denominator, wasted trips per 100 cases, duplicate allocations, acceptance latency, Brier score/calibration bins and data age. Report paired differences and bootstrap intervals (resample whole episodes if events correlated); no preselected favorable results. A simulation is not evidence of clinical effectiveness. A deterministic fixture benchmark is enough if full simulator misses the cut line.

Demo: old report vs recently ready farther hospital -> why card -> two crews compete for one bundle -> one hold, one conflict/fallback -> hospital diversion -> crew confirms alternate -> handover and event log. If ready, add simulated flood route and evaluation chart. Explicitly state all capacity/clinical inputs and performance results are synthetic. Keep local deployment, saved routes and recorded walkthrough as backup.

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

## Costs and resources

Local infrastructure is preferred. Open-source software does not imply zero infrastructure, support, licensing or messaging costs. Hosting, data-provider and messaging prices are not verified; no budget or pricing guarantee is made. A laptop capable of running the chosen stack, shared repository, supported database versions, and agreed synthetic fixtures are prerequisites.

## Risk and contingency

| Risk | Mitigation | Trigger |
|---|---|---|
| Environment failure | Validate Docker/database first; local backup | Hour 2 gate misses |
| Transaction defects | Prioritize real DB tests over visual features | Any allocation invariant fails |
| Integration delay | Freeze contracts, fixture provider, polling fallback | Provider unavailable or schema mismatch |
| Scope creep | Drop P1/P2, freeze hour 16 | P0 gate not met by hour 14 |
| Demo failure | Saved routes and recorded walkthrough | Rehearsal instability |
| Misleading claims | Synthetic labels, report failed cases and uncertainty | Any result presented as clinical efficacy |

## Viability beyond demo

Public health agencies, ambulance fleets and hospital networks are candidate stakeholders from the presentation. SaaS and city licensing are unvalidated business hypotheses. Real-world rollout requires the clinical, legal, security, operational and data agreements in CONSTRAINTS.md. No pilot readiness is established.

## Related documents

- [PROJECT_OVERVIEW.md](PROJECT_OVERVIEW.md)
- [MASTER_PLAN.md](MASTER_PLAN.md)
- [PROJECT_SCOPE.md](PROJECT_SCOPE.md)
- [REQUIREMENTS.md](REQUIREMENTS.md)
- [CONSTRAINTS.md](CONSTRAINTS.md)

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial foundation extraction and engineering traceability for team review |
