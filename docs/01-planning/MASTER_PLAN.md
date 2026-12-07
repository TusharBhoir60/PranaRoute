# PranaRoute v4 — Hybrid Master Development Plan

**Status:** Proposed development baseline | **Scope:** Synthetic-data hackathon demonstration, not clinical deployment | **Team:** 3–4 developers | **Time:** 18 hours

**Source basis:** Original Team Crazzy presentation, PranaRoute v2 Review and Refined Plan (7 pages), Claude's PranaRoute v3 Detailed Plan, Constraints and Ideas (33 pages), and our previous v3 development review. This document resolves design conflicts rather than reproducing the source documents. New configuration values, schemas and workflows are proposed engineering decisions, not verified clinical protocols or measured results.

## 1. Product definition

**Title:** Intelligent Emergency Routing, Reliability-Aware Hospital Selection & Hospital-Confirmed Resource Coordination.

**Tagline:** Not the nearest hospital. The right hospital, sooner.

PranaRoute is a logistics and decision-support platform for trained emergency crews and receiving hospitals. It filters clinically suitable destinations, forecasts readiness at arrival, compares expected treatment delays, requests hospital acknowledgement, coordinates staffed resource capacity and supports safe clinician-directed rerouting and pre-arrival communication. It records outcomes for subsequent evaluation and reliability learning.

Primary users: ambulance crew, dispatcher, ER charge nurse/doctor and hospital capacity manager. Admin/demo operator manages synthetic scenarios. Family access is a later optional feature.

The system does not diagnose, prescribe, guarantee a bed or treatment, replace clinical judgement, or delay necessary transport. No real patient data or real ambulance dispatch is permitted in the MVP. Live deployment requires agreements, clinician-approved protocols, legal/security review and regulatory classification.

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

## 4. Readiness data and estimation

A readiness report includes facility ID, resource type, staffed free count, operational status, source, observed_at, received_at, reporting actor, source event ID, monotonic version and simulated flag. Use UUIDs internally; optional ABDM facility identifier can be mapped later. Do not invent official facility IDs. Server records reception time without replacing source observation time; delayed or timestamp-free reports must not become falsely fresh. Reject implausible future timestamps and stale versions for authoritative updates. Store corrections and disagreement reasons.

Source hierarchy: incident-specific ER acceptance (highest for that incident); authenticated staff pulse; verified external feed (future); crew observation (review evidence); historical prior. A newer conflicting report triggers review or an unconfirmed flag, not an automatic assumption of readiness. One acceptance does not globally reset hospital readiness or imply other beds are available.

Let `pi` be the historical readiness rate for a resource bundle and time window, `p0` the report-implied seeded probability, `r` a separately learned reporting-reliability weight, `lambda` the decay constant per minute, and `age` the elapsed minutes since the report. Forecast at arrival:

```text
p0_eff = r*p0 + (1-r)*pi
p_arrival = pi + (p0_eff-pi)*exp(-lambda*(age+ETA))
```

This is a heuristic forecast, not a calibrated clinical probability. Reliability weighting is a configurable model option; compare against r=1 and a prior-only baseline before claiming value. If data is missing, use a labeled prior/unknown state and request verification. Clamp probability inputs to [0,1], require nonnegative finite time, and expose parameters and snapshot version. A current confirmed full/closed resource cannot receive a new hold. A future-readiness estimate may remain nonzero, but cannot create capacity. Do not use an arbitrary 5% floor to override a closure.

Distinguish forecast readiness, report quality, and hospital acknowledgement. Crew sees source and age, data quality High/Medium/Low/Unknown (not falsely precise percentages), and separate request/hold status. Numerical estimates may appear on the demo/admin explanation screen with a synthetic label. A 45-minute threshold triggers a refresh request; proposed quality rules: missing/conflicting or >90 min = low/unknown; <=30 min and adequate verified history = high; otherwise medium. Acknowledgement is incident-specific and distinct from quality. Thresholds are demonstration defaults.

Reliability: Beta(1,1) neutral prior or explicitly labeled seed history. `r=alpha/(alpha+beta)`. Increment alpha for verified agreement, beta for verified disagreement, once per unique report/outcome pair, ideally stratified by resource and prediction horizon. Do not punish honest declines, unexplained diversions or missing observations. Arrival geofence and ER receipt alone do not prove treatment readiness; verify the actual staffed resources. Record inconclusive outcomes separately; distinguish readiness from acceptance and treatment time. If discounting old evidence later, decay excess counts toward the prior, not zero. Only accepted/visited hospitals produce many outcomes, so selection bias must be acknowledged. MVP reliability feedback is optional and does not automatically recalibrate production routing.

## 5. Ranking and explainability

Use explicit success and failure branches to avoid double-counting door time in Claude's fallback penalty:

```text
T_success(h) = travel_to_h + door_to_treatment_if_ready(h)
T_failure(h,b) = travel_to_h + detection_and_retriage(h)
                 + transfer_to_backup(h,b) + backup_door_time(b)
ETT(h) = p_arrival(h)*T_success(h) + (1-p_arrival(h))*T_failure(h,b)
```

The failure branch assumes the specified backup is ready; label this simplification, and do not invent a finite backup ETA when none exists. Mark fallback unavailable/unresolved risk and require manual coordination. Re-evaluate alternate capability and route from the correct location. Seeded door time may include team mobilization and queue estimates; avoid counting inbound demand twice. A simple demo queue term may be added only if explicit, tested and documented.

For synthetic deadline comparisons, where B is remaining time from known first medical contact to an explicitly configured target:

```text
P_on_time = p_arrival*I(T_success <= B) + (1-p_arrival)*I(T_failure <= B)
```

This is a two-branch estimate using deterministic times, not a calibrated clinical guarantee. If the first-contact time is missing, show deadline probability unavailable. Show negative/expired time budget without withholding care. Rank by ETT for the essential MVP; optionally compare deadline-first ranking for a clinician-approved/simulated pathway, with ETT as tie-breaker. Do not silently switch objectives. Use deterministic tie-breaking (ETT, travel, facility ID) and store the policy version.

Original illustrative comparison: Hospital A, travel 11 min, ready 55%; B, travel 16 min, ready 95%; both door time 3 min; additional failure delay 45 min. A=34.25 min, B=21.25 min. Break-even additional delay=12.5 min; at 10 min A wins by 1 min. These are synthetic assumptions, not patient predictions or observed time savings. The example uses the older incremental-penalty form, equivalent only when T_failure=T_success+penalty.

The 'Why this hospital?' card shows travel, expected door time, readiness source/age, forecast quality, confirmed staffed-capacity snapshot, fallback assumptions, explanation of alternatives/exclusions, and acceptance status. No payment preference may trump safety or suitability. Record the rules version, rank snapshot and override reason; crew can override without a mandatory typing step that delays transport.

## 6. Capacity and hospital coordination (core invariant)

Use a configurable resource bundle (e.g. receiving bay + staffed cath-lab allocation + monitored bed), not a universal ICU requirement. The synthetic MVP uses integer resource units; real cath-lab scheduling/time overlaps and bundle necessity require clinical and operational review. Allocate all required units or none.

`allocatable(resource) = max(0, latest_confirmed_staffed_free_count - active_unconsumed_hold_units)`.

Pending requests are soft demand for ranking, not reserved beds. Subtract them from an optional demand forecast, not again from transactional capacity. Count each incident once in any demand term. The confirmed count contract represents currently physically unoccupied staffed units, including units earmarked for pre-arrival holds; admissions consume the count. If an external feed excludes holds already, normalize before use. On handover, decrement free count and mark hold consumed in the same transaction; never double subtract. Capacity drops may make outstanding obligations exceed free units; block new holds, mark affected commitments at risk, and notify ER/dispatch for reconciliation instead of pretending physical capacity can be guaranteed.

### 6.1 Separate state machines

- Incident: CREATED -> EN_ROUTE -> ARRIVED -> HANDED_OVER; CANCELLED terminal alternative. An unconfirmed destination is allowed; clinical transport is not gated on acceptance.
- Request: PENDING -> ACCEPTED_HELD / ACCEPTED_OFFER / REJECTED / TIMED_OUT / CANCELLED / CAPACITY_CONFLICT. Late accept is rejected. An offer is not a hold.
- Hold: ACTIVE -> CONSUMED / RELEASED / EXPIRED / REVOKED; AT_RISK is a flag on ACTIVE. Server expiry is authoritative; expired records cannot be revived.
- Destination: crew-confirmed facility plus revision number and confirmation state. Only crew-authorized changes update destination. Dispatch can assist/log emergency override under the defined authority policy.

### 6.2 Transactional acceptance

Every acceptance is authenticated to the hospital/request. A single PostgreSQL transaction:

1. Lock the incident row; check current revision, role, ownership, pending request ID, server time and request expiry. Return the stored result for a valid duplicate idempotency key; reject superseded commands.
2. Lock all relevant resource rows in deterministic order (hospital ID, resource type). All capacity writers follow this lock protocol. Read the current capacity version and count, and count only valid, unconsumed holds using server time. Expired holds are excluded immediately, even before cleanup.
3. Check that every bundle resource is available and the incident has no conflicting active hold. Reject with a conflict if any fails. Enforce unique active hold per incident and explicit expiry transitions; reconcile expired rows before new allocation.
4. Insert hold and resource allocations, update request/incident coordination state and write an event/outbox record in the same transaction. Commit, then broadcast. Return authoritative snapshot with version and expiry.
5. On retryable deadlock/serialization failure, retry boundedly with the same idempotency key. On database failure, report unconfirmed. Do not use Redis to bypass the transaction.

Release and renewal validate ownership, active state, server expiry, expected version and authorized actor. A GPS heartbeat is not sufficient to renew. Hospital-authorized renewal uses an updated ETA plus buffer, bounded by a configurable policy. Initial proposed hold lifetime is max(20 min, ETA + 10 min), subject to hospital acceptance. Sweeper marks expired requests/holds and emits events; correctness does not depend on sweep timing. Handover consumes rather than silently releases the resource; discharge is a separate capacity update.

### 6.3 Fallback and rerouting

60-second request window is not a waiting requirement. Request may time out while moving. MVP allows at most one pending request per incident. On rejection/timeout, request the next revalidated candidate without changing the vehicle destination; an alternate acceptance is an ACCEPTED_OFFER until the crew confirms and capacity allocation succeeds. A late acceptance never allocates. If no candidate responds, alert dispatch and maintain a clinician-directed plan.

For a nonurgent switch with an existing valid hold, retain it while seeking a conditional offer at the alternate hospital. When crew confirms, atomically allocate the new bundle, release the old hold, update the destination revision and emit events in one transaction. If new capacity disappears, roll back and retain the old valid hold. Never promise two physical beds or describe the alternate offer as guaranteed. For a safety-critical change or a revoked old hold, do not hide the loss of readiness or wait for software; crew may change destination immediately as unconfirmed and request acknowledgement. An ordinary improvement threshold of 5 min, cooldown of 3 min and no routine suggestion in the last 3 min reduce churn; safety events bypass them. Routine optimization switch is stretch, forced diversion fallback is essential.

## 7. Routing, real-time events and offline

RoutingProvider returns geometry, duration, distance, restriction snapshot, source, computed_at and route availability. Fixture routes have explicit synthetic labels. GraphHopper is optional after the core path works; benchmark eight candidate routes, use a clipped Mumbai extract and a supported custom-model configuration. Confirmed flood closures or impassable roads are excluded; unknown flood depth is not a safe route assumption. Only verified passable congestion segments get speed penalties. If no route is found, show unavailable, dispatch/manual routing, no fake ETA. For stretch flood demo, use an actual test graph or clearly labeled fixture route switch.

MapLibre with self-hosted/authorized map assets if available; otherwise local schematic map with route and hazard GeoJSON. Do not bulk-prefetch public OSM tiles. Retain attribution and comply with map license. Cache app shell, permitted route geometry, facility contact references and the last state timestamp; no promise of offline live rerouting or continuous background GPS. Simulated vehicle replay is primary; real device GPS is optional. On reconnect fetch authoritative snapshot and resume events by sequence; never assume a cached hold remains valid. Queue only authorized idempotent data submissions; expired acceptance and destination commands require revalidation, not blind replay.

Persist event sequence, version and minimal typed payload with the state change. WebSocket is notification transport, not truth. Suggested event names: incident.created, ranking.updated, request.created, request.closed, hold.created, hold.updated, hold.expired, hold.revoked, destination.changed, vitals.updated, incident.arrived, incident.handed_over. Scope each subscription to role and incident/facility; avoid clinical data in global broadcasts and persisted general audit events. Poll when socket unavailable.

## 8. Security and privacy

Use synthetic vitals and incident identifiers. Do not collect names, phone numbers, Aadhaar, ABHA or actual patient records in MVP. Collect only fields needed by the chosen pathway. Explicit allowlist response serializers for dispatch, crew, ER and optional family views; do not serialize full DB objects. No external AI services receive clinical payloads. TLS for deployed traffic, secure secret management, server-side role and object checks, rate limits, no secrets in source or logs. Demo accounts are not production authentication. Alert previews are generic with no clinical content. Audit records must be minimized and access-controlled; even pseudonymous IDs/times may permit linkage. Do not describe pseudonymization as anonymity.

Proposed synthetic retention exercise: delete incident clinical payloads 24 hours after handover or cancellation (define abandonment and backup handling), remove cached copies and ensure events/logs don't retain clinical fields. Keep only minimal decision/access audit under a reviewed retention rule; real retention and legal obligations are unresolved. Family tracking is later: opaque 128-bit or stronger cryptographic token, stored hashed, scoped read-only, rate-limited, expiry and revocation; share QR/link rather than collect phone numbers. Only destination/ETA/arrival status; no vitals or clinical details. No clinical or legal compliance claims until reviewed.

## 9. Data model and interface contracts

| Entity | Key fields / constraints |
|---|---|
| User | id, role, facility_id or crew assignment, auth identity |
| Facility | id, optional registry ID, display name, point, stabilization status, scheme metadata |
| Capability | facility, service, exists/staffed/equipment flags, status, source, observed time, rule version |
| Resource capacity | facility, resource type, staffed free count >=0, version, observed time |
| Readiness report | source event ID unique, facility, resource, source, observed_at, received_at, simulated |
| Incident | id, crew, state, destination, destination revision, FMC time optional, synthetic flag |
| Clinical payload | incident, crew-entered syndrome/acuity, optional minimum vitals, purge_at |
| Rank snapshot | incident, inputs/version, travel/door/fallback times, forecast, ETT, explanation, excluded reasons |
| Request | id, incident, facility, state, revision, expiry, actor and reason |
| Hold | id, incident, facility, request, state, expires_at, version; one ACTIVE per incident |
| Hold allocation | hold ID, resource type, positive integer units; unique hold/resource |
| Outcome | unique verified observation ID, report reference, readiness observed, reason/evidence, timestamps |
| Reliability | facility, resource, alpha, beta, sample count, model version |
| Event/outbox | sequence, scope, type, state version, minimal payload, delivery status |
| Audit | actor, action, incident/resource reference, timestamp, reason code, rule version |

Suggested REST endpoints (prefix `/api/v1`):

```text
POST /incidents
GET  /incidents/{id}
GET  /hospitals
POST /hospitals/{id}/readiness
POST /incidents/{id}/rank
POST /incidents/{id}/destination
POST /incidents/{id}/requests
POST /requests/{id}/accept
POST /requests/{id}/reject
POST /holds/{id}/renew
POST /holds/{id}/release
POST /incidents/{id}/diversion
POST /incidents/{id}/vitals
POST /incidents/{id}/arrive
POST /incidents/{id}/handover
GET  /incidents/{id}/events?after=sequence
GET  /flood-zones
POST /simulation/run
WS   /ws/incidents/{id}
```

Destination endpoint handles authorized crew selection/atomic switch. Mutations take idempotency key and expected state revision when applicable; use consistent error codes for stale version, expiry, capacity conflict, forbidden, service unavailable. All timestamps UTC on backend; format local time in UI. Freeze OpenAPI schemas and event examples before parallel work. Do not expose raw capacity mutation or force-accept to unauthorized roles.

## 10. Screens and usability

Crew: pre-filled incident, syndrome/acuity selection, large controls, recommended hospital with ETA/ETT and source age, two alternatives, accept status, route geometry, call/manual coordination, clinical override, offline banner. No driver interaction while driving. English first with externalized strings for Marathi/Hindi later.

Dispatch: map/schematic, active incidents, ranking explanations, flood simulation switch, timeout/diversion notifications and manual coordination.

Hospital: assigned incoming requests only, countdown, one-tap accept/reject and coded reason, staffed resource pulse, optional minimum clinical pre-alert/vitals, preparation/arrival/handover acknowledgements. A conditional response does not create a hold until the resource transaction passes.

Admin/simulator: synthetic scenario reset, policy settings, event timeline, evidence export, fixture provenance and evaluation results. Separate from clinical role permissions. Optional simulator UI only after core path; CLI/report sufficient initially.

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

## 14. Repository and OpenCode model plan

```text
pranaroute/
  AGENTS.md  README.md  .env.example  docker-compose.yml
  docs/{REQUIREMENTS,ARCHITECTURE,API_CONTRACT,SAFETY,DECISIONS}.md
  apps/web/src/{features,components,api,pages,i18n}/
  backend/app/{api,core,models,schemas,repositories,services,adapters,events}/
  backend/migrations/  backend/tests/
  data/{hospitals.json,readiness.json,routes.json,flood_zones.geojson,scenarios.json}
  simulation/  infrastructure/graphhopper/
```

Primary OpenCode models: MiniMax-M3.1-Flash (backend, transactions, tests, integration); GLM-5.3-Flash (frontend, mapping, role screens). Specialist: Nemotron 3 Ultra (architecture and algorithm review); Mistral Large 4 (independent security/concurrency review); Hy4 Flash Free (fixtures/docs utilities); Inkling 2 Small (hard integration bugs); SubQ Savant Free (repository analysis only if code-sharing policy permits). These are workflow suggestions, not verified performance rankings. Never send actual secrets or patient data to model providers.

First task: use Nemotron 3 Ultra in planning/read-only mode to write SRS, architecture decision records, state machine, SQL migration design, API/event contracts and AGENTS.md. Require consistency with this baseline, call out uncertainties, avoid inventing clinical rules. Then MiniMax implements migrations and ranking/hold tests before UI integration; GLM builds UI against frozen mock contracts. Each task must include changed files, tests run, known limitations and explicit acceptance criteria. Do not allow multiple agents to change shared contracts simultaneously without review.

## 15. Constraint register reconciliation and blockers

Claude's 36 constraints (D1–D8, L1–L9, T1–T9, H1–H5, P1–P5) remain traceable to the original v3 PDF. The binding interpretations above supersede conflicting rows: D1/D3 no assumption of a live feed; D2/D8 forecast vs evidence; D4/L6 versioned clinical rules; D5/D6/T1/T2 synthetic traffic/hazards, closures and licensed mapping; D7 emergency affordability preference; L1/L2/H3 clinician authority; L3–L5/L7/L8/L9 no regulatory, privacy, messaging or impact overclaims; T3/T6/T9 server authority and stale-state display; T4 single transactional allocator; T5/T7 event recovery and authorization; T8 local demo; H1/H2/H4/H5 fast, usable, explainable workflow; P1–P5 scope, adapters, freeze, event rules, backup owners.

Open before development: confirm event rules and pre-build permissions, designate critical module owners, choose local supported DB/map versions and validate laptop setup, agree synthetic fixture assumptions and API state machine. Open before optional route/simulation features: map license, GraphHopper routing benchmark, independently seeded truth generation, actual phone testing. Open before any real pilot: hospital and dispatch agreements; verified data source and capacity semantics; clinician sign-off and staff usability testing; medical-device classification; applicable DPDP/privacy and emergency-duty review, responsibility and retention agreements; security assessment and messaging approvals. The current BMC dashboard/API, legal commencement dates, clinical guideline applicability, real traffic licensing and provider approval timelines remain unverified here. The Maharashtra 108 transfer figure in the source is statewide and does not quantify avoidable transfers. No claimed 33% or 50% clinical benefit.

## 16. Source and verification notes

- Original presentation, slides 2–8: product, architecture, prototype and initial scope.
- v2 review, pp. 1–7: unified ETT/readiness idea, handshake, capacity and scope fixes.
- Claude v3 detailed plan, pp. 4–9: constraint register; pp. 9–21: operational and legal concerns; pp. 22–25: architecture, data, equations; pp. 26–28: loopholes; pp. 28–33: simulation, demonstration and unresolved items.
- Our previous v3 chat: PostgreSQL transaction alternative, arrival-time forecasting, API/repository outline, model allocation, confirmed-readiness comparator.
- Technical references checked for this hybrid: PostgreSQL explicit locking (https://www.postgresql.org/docs/18/explicit-locking.html), GraphHopper custom model guide (https://docs.graphhopper.com/guides/custom-model), OSM Foundation tile policy (https://operations.osmfoundation.org/policies/tiles/). Pin the actual software versions and test configuration rather than treating documentation as executed evidence.

**Final decision:** Freeze v4 as the proposed engineering baseline after team review. Implement and test the synthetic closed-loop coordination workflow first. This document is a plan, not deployed code, a clinically validated product, or a completed simulation.


## Foundation document control

Packaged unchanged above from the supplied v4 baseline. Team approval remains pending; no implementation status is inferred. See [scope](PROJECT_SCOPE.md), [requirements](REQUIREMENTS.md), [constraints](CONSTRAINTS.md), [feasibility](FEASIBILITY.md) and [overview](PROJECT_OVERVIEW.md).
