# PranaRoute — Data sources, fixtures and simulation design

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Data governance and provenance

No real patients, dispatch, live capacity, verified clinical guidance or official facility ID in MVP. Eight invented profiles with synthetic capability/readiness/locations (or real road geography explicitly labeled simulated). Original deck hospital names and reported figures are historical motivation, not availability evidence. Each fixture manifest includes schema_version, fixture_version, simulated=true, source_description, generated_at, seed, license if real geometry, assumptions and creator. Separate immutable fixture inputs from runtime observations and policy outcomes. Validate before seeding; deterministic IDs or stable fixture keys, never reuse real identifiers. Admin-only explicit reset of isolated DB; no reset on restart.

| File (proposed) | Fields / semantics |
|---|---|
| data/hospitals.json | fixture_key, display_name (Demo Hospital A–H), coordinates, stabilization flag, services/staff/equipment/status |
| data/readiness.json | facility_key, resource_type, count, source, observation offset, received offset, source_event_id/version, status, synthetic flag |
| data/routes.json | origin/destination fixture keys, duration_min, distance_m, geometry GeoJSON, closure dependencies, restriction_version, source=FIXTURE |
| data/flood_zones.geojson | polygons, synthetic flag, status IMPASSABLE/UNKNOWN/PASSABLE, scenario version |
| data/scenarios.json | fixed start time, incident templates, actor assignments, report delays, capacity changes, response schedules |
| data/rulesets/suspected_stemi_demo.json | version, owner slot, DRAFT_SYNTHETIC, known capability requirements, bundle units |
| data/policies/ett_demo.json | version, priors, p0 values, decay, tie-break, TTL and fallback rules |
| data/manifest.json | hashes, provenance, schema/seed/license, generation notes |

All JSON validated against typed schemas; UTC absolute times generated from deterministic offsets for replay; interactive demo resets relative to server time to avoid accidental expiry. Explicitly label replay clock; DB uses real server time for interactive hold expiry. Coordinates valid lon/lat; GeoJSON coordinate order longitude, latitude. Route fixtures need both origin→facility and facility→backup paths; no reverse-route inference. Closure affected routes have explicitly available alternate fixture or unavailable. Do not calculate navigation from schematic.

## 2. Minimum P0 fixture matrix (proposed)

| Profile | Synthetic condition | Purpose |
|---|---|---|
| A | capable, older open report, one bundle | readiness decay, contention |
| B | capable, recent open, two bundles | ETT preference, alternate |
| C | missing staffed capability | excluded known unsuitable |
| D | unknown equipment/capability | unknown not verified |
| E | confirmed full | cannot allocate |
| F | capable, closure blocks route | no route / explicit detour fixture |
| G | known stabilization capability only | clinician-directed manual option |
| H | conflicting/stale report | unconfirmed and verification |

Separate fixtures for illustrative ETT values (A=34.25/B=21.25), capacity-one races (20 distinct incidents), capacity-two, missing one resource, expired request/hold, wrong revision, drop below obligations, rejection and forced diversion, disconnect and handover. Use seed profiles for three operational screens. Assign synthetic crew A/B and facility-scoped hospital users. No external provider keys. Test fixture data must not be confused with measured clinical outcomes.

## 3. Optional routing/provider integration

Provider interface returns availability, geometry, duration, distance, restrictions version, source and computed_at. Default deterministic FixtureRoutingProvider. GraphHopper optional on clipped Mumbai OSM extract only if configuration, licenses and benchmark pass. Real road geometry not live traffic or readiness; traffic and closure inputs remain synthetic. Known impassable segments excluded, unknown depth not safe assertion. No bulk prefetch public OSM tiles; use permitted local assets and attribution, fallback schematic. Benchmark eight routes, failure handling, no route, closure behavior and local startup; record actual evidence rather than claim success.

## 4. P1 independent simulator design

Use separate truth generator and policy-facing observation feed. Truth includes staffed-resource state, arrivals/discharges, travel hazards, response behavior and actual treatment readiness/times; observation reports delayed/noisy/missing. Policy cannot access truth except idealized oracle comparator. Common exogenous event streams and random seeds across policies, each owns independent occupancy and hold decisions. Generate deterministic episode seeds; separate tuning and held-out evaluation seeds. Model policy-induced queue and capacity changes; avoid replaying another policy's resulting occupancy. Compare single journey ranking separately from concurrent coordination. CLI/report acceptable; simulator UI optional.

Proposed simulator event loop:

```text
for episode_seed in heldout_seeds:
  exogenous = generate_environment(episode_seed)
  for policy in policies:
    env = clone_initial_state(exogenous)
    while event_queue:
      advance_to_next_event()
      apply_exogenous_truth_changes()
      publish_only_observations_due()
      choose_using_policy_visible_state()
      apply_same_handshake_and_capacity_rules_where_applicable()
      record_actual_outcomes_and_failures()
    export_episode_metrics()
```

Policies: nearest regardless of capability (unsafe historical comparator, never crew option); nearest capable; nearest capable confirmed readiness with same coordination as hybrid; ETT hybrid (optional deadline ablation separately); perfect-information idealized benchmark with same safety/resource constraints. Policy 3 isolates prediction benefit. Distinguish changes to ranking vs coordination; document comparator assumptions and unresolved cases. Do not tune on evaluation seeds or choose favorable runs.

Target 1,000 synthetic incidents, eight facilities, report interval 30 min, seeded error hypothesis 10%, sensitivity 0–30%; multiple pulse intervals, penalties, closure and congestion scenarios. No claim that these reflect Mumbai reality. If time constrained, deterministic benchmark and concurrency tests satisfy core demo, not statistical impact evidence.

## 5. Evaluation outputs and denominators

| Metric | Definition |
|---|---|
| Mean/median/p90 treatment time | completed synthetic cases only; show n and unresolved/failed count separately |
| Deadline completion | on-time completed / all eligible simulated episodes with known target; disclose missing targets |
| Wasted journeys | redirects after unsuccessful arrival per 100 simulated cases; distinguish safety diversions |
| Duplicate allocation | count resource overallocations attributable to allocation races; separate external capacity drops |
| Acceptance latency | request creation to terminal response; timeouts/rejections separate |
| Brier score | mean squared forecast error on conclusive binary observations, n and selection bias |
| Calibration | predicted vs observed readiness by bins, n per bin; not validated clinical probability |
| Data age | observation-to-decision/arrival time distribution |
| Paired differences | same episode seed, policy difference; bootstrap whole episodes if correlated |

Store config/hash, seeds, policy/rules version, input provenance, counts, output CSV/JSON and report. Mark every metric synthetic. Do not report transfer or mortality reduction as measured; no 33%/50% clinical impact claim. Reliability learning optional, dedup verified observations, exclude inconclusive. Test no hidden truth leakage and repeated seed reproducibility (T15).

## 6. Demo acceptance path

Start local isolated seeded state → clinician-entered suspected-STEMI incident → older/nearer vs newer/farther ranking explanation → two crews contend for one bundle (one successful hold, other explicit conflict/fallback) → hospital diversion → crew confirms alternate, new request/hold → scoped pre-alert → arrival and handover → event/audit trace. Add no-route fixture and disconnect recovery; optional GraphHopper closure or simulator chart only after P0 gate. Preserve test logs and exact fixture versions; saved walkthrough backup. FR-03/04/06/09/13/14, T02–T05,T07,T11–T15. Related [ALGORITHM_DESIGN](ALGORITHM_DESIGN.md), [TECH_STACK](TECH_STACK.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
