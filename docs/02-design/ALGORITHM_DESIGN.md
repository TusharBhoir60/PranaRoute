# PranaRoute — Algorithm design and mathematical models

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Inputs and boundaries

Deterministic decision support, not diagnosis or validated clinical prediction. One clinician-entered suspected-STEMI demo pathway. Versioned rules file contains pathway, owner, DRAFT_SYNTHETIC status, service/staff/equipment requirements, positive integer resource bundle, stabilization capability, model policy and parameters. Example demo bundle: receiving bay, staffed cath-lab unit, monitored bed; not a clinical prescription. Unknown suitability is never verified suitable. Vitals optional; never infer acuity automatically.

Inputs: incident origin, pathway, current server time, facility capability and confirmed resource counts, latest source report and age, prior and report-implied probability, reliability weight, route duration/geometry and restriction version, seeded door times, candidate-to-backup route. Store immutable version references in rank snapshot; if changed, recompute for request/accept as relevant. No external provider request inside allocation transaction.

## 2. Capability and route gating (FR-02,09; T01,13)

```text
for each facility:
  if required service/staff/equipment is missing, false or unverified:
      excluded(reason)   # unknown distinct from no
  elif confirmed closed or required resource confirmed full:
      unconfirmed/unavailable(reason)  # never issue new hold
  elif route unavailable or intersects confirmed impassable closure:
      excluded(NO_ROUTE)
  else:
      candidate for forecast and ranking
if no eligible definitive-care candidates:
  show clinician-directed stabilization/manual coordination
```

Proposed conservative gating for confirmed full/closed: list separately rather than rank as ready, even if future forecast is positive. Never manufacture a finite ETA or verified safe route from unknown flood depth. Payment/empanelment is advisory only. Candidate eligibility does not imply hospital acceptance. Stabilization facilities require separately known capability and clinician selection; no auto treatment choice.

## 3. Readiness forecasting (FR-03; T02)

Let prior `pi`, report-implied readiness `p0`, reporting reliability `r` in [0,1]; decay `lambda >=0` per minute; observation age and ETA finite and nonnegative in minutes.

```text
p0_eff = r*p0 + (1-r)*pi
p_arrival = pi + (p0_eff-pi)*exp(-lambda*(age+ETA))
```

Use source observation time, not receive time. Reject implausible future observations and stale source versions; missing time or conflicting report -> unconfirmed/unknown quality, prior only for explanation (no fabricated verified count). Clamp finite probabilities; reject NaN/Infinity, negative age/ETA/lambda. A missing prior is unknown, not arbitrary default. Demo proposal: `pi=.5`, `p0=.95` for authenticated open, `.05` for full, `lambda=ln(2)/45`, `r=1` unless labeled seeded history. These are synthetic assumptions, configurable and not calibrated; full remains ineligible for a hold regardless of forecast. With age=30, ETA=15 and r=1, open forecast=.725, full=.275; as age grows both approach .5. With r=0.5, open forecast=.6125. Compare r=1 and prior-only baselines.

Quality independent of probability: missing/conflict or >90 minutes -> low/unknown; <=30 minutes with adequate verified history -> high; otherwise medium. 45-minute threshold triggers verification request. Proposed implementation makes adequate history explicit via configurable minimum conclusive sample count (team decision); unknown if absent. Source hierarchy: incident acceptance scoped to that incident > staff pulse > future verified feed > crew observation for review > prior. A newer disagreement is flagged, not silently resolved; acceptance does not refresh global count.

## 4. ETT objective (FR-04; T03)

For candidate h and an independently suitable reachable fallback b:

```text
T_success = travel_to_h + door_to_treatment_if_ready(h)
T_failure = travel_to_h + detection_and_retriage(h)
            + transfer_to_backup(h,b) + backup_door_time(b)
ETT = p_arrival*T_success + (1-p_arrival)*T_failure
```

Failure branch assumes b ready; clearly disclose simplification. Transfer originates at h, not ambulance origin. Door time counted once per branch; do not add expected queue again if in seeded door time. Choose fallback deterministically from other eligible facilities with known inter-facility route, minimizing failure time, tie by ID (proposed); shadow transport alternatives from current origin are separate. If no fallback exists, ETT=null and unresolved risk; show available travel/success components and manual coordination rather than silently dropping the facility or claiming best. Sort finite ETT by `(ett_minutes,travel_minutes,facility_id)`, using full precision not rounded display; unresolved rows separate. Up to two ranked alternatives, not held. Rank results must include excluded reason and assumptions.

Illustrative baseline example uses equivalent incremental failure penalty form when failure=success+45: A travel 11, door 3, p=.55 -> 34.25 min; B travel 16, door 3, p=.95 -> 21.25 min. Break-even penalty `(19-14)/(.95-.55)=12.5`; at 10 min A=18.5, B=19.5. This is synthetic, not efficacy evidence. Test p=0/1, equal ties, missing route, unknown prior, missing backup, stale observation, no candidates and finite input validation.

Optional synthetic deadline metric: B=remaining time from known first medical contact to configured demo target; `P_on_time=p*I(T_success<=B)+(1-p)*I(T_failure<=B)`. Missing FMC/target -> unavailable; expired B shown, never withhold care. P0 ETT only; optional alternative objective explicitly named and versioned, never silently switch.

## 5. Coordination and rerouting logic (T04–T10)

Ranking does not reserve. On crew selection, create 60-second pending request, revalidate destination/revision and one pending invariant. Hospital accept selected destination -> transactional all-or-nothing bundle; alternate -> conditional offer only. `allocatable=max(0, confirmed_staffed_free-active_unconsumed_unexpired_allocations)`; no pending demand double-count. Capacity underflow flags all affected commitments at risk; no new hold. See DB for exact lock/expiry/idempotency rules.

Timeout or decline: close request, obtain latest candidate inputs and offer/request alternate according to authorized workflow, do not change vehicle route. Crew can override with coded reason without mandatory typing, necessary transport proceeds. Forced safety diversion bypasses thresholds, clears obsolete coordination and permits unconfirmed destination. P1 routine suggestion: improvement >=5 minutes, 3-minute cooldown, no routine suggestion within 3 minutes of arrival; no delay for safety event. P1 ordinary swap uses conditional offer then atomic allocation/release; failed swap preserves old valid hold. Do not represent backup as reserved. No autonomous destination changes.

## 6. Optional reliability learning (FR-14/T15)

Beta prior alpha=beta=1 unless labeled synthetic history. `r=alpha/(alpha+beta)`. For a unique verified report/outcome pair, increment alpha on agreement, beta on disagreement; inconclusive/declines/no observations do not update. Deduplicate; stratify by resource and horizon when enough data. Geofence/receipt alone not proof of staffed readiness. Selection bias (only visited/accepted destinations observed) and small sample sizes disclosed. Do not automatically recalibrate production routing. Compare calibration and ranking on independent seeds; no claims from fixture examples. If later aging evidence, decay excess above prior, not counts to zero.

Related [DATA_AND_SIMULATION](DATA_AND_SIMULATION.md), [DATABASE_SCHEMA](DATABASE_SCHEMA.md), [API_SPECIFICATIONS](API_SPECIFICATIONS.md). All numeric values except v4 defaults are proposed fixture parameters.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
