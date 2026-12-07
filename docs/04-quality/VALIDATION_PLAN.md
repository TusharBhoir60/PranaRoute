# PranaRoute — Validation and evidence plan

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed quality specification; no implementation or test execution claimed.

**Sources:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [DATA_AND_SIMULATION](../02-design/DATA_AND_SIMULATION.md), [ALGORITHM_DESIGN](../02-design/ALGORITHM_DESIGN.md), [ACCEPTANCE_CRITERIA](ACCEPTANCE_CRITERIA.md). This is a synthetic demonstration validation plan, not medical-device validation or a trial protocol.

## 1. Separate claims and evidence

| Claim class | Allowed evidence | Not established |
|---|---|---|
| Formula correctness | Independent hand-calculated examples and unit assertions | Real-world predictive validity |
| Resource coordination integrity | Committed-state DB contention and rollback tests | Guaranteed staffed bed or treatment |
| Workflow usability | Scripted role rehearsal, timed synthetic intake, documented observations | Clinical human-factors validation |
| Resilience | Injected disconnect/DB failure, snapshot recovery and fixture no-route tests | Real ambulance service reliability |
| Simulation comparison (P1) | Reproducible independent synthetic runs, uncertainty and failure counts | Mortality reduction, actual transfer savings or clinical benefit |
| Deployment readiness | Local setup/test evidence; hosted tests only if performed | Production/legal compliance or hospital adoption |

## 2. Minimum deterministic validation

Use eight labeled invented facilities, two synthetic crews, one suspected-STEMI logistics pathway, known resource bundle, route matrix, readiness timestamps and one closure scenario. Freeze fixture/policy/rules versions. Keep a simple manual oracle for each fixture separate from implementation. Validate all IDs, referential links, finite durations, counts >=0, source observation timestamps and report versions, and synthetic flags before seed. Review the v4 master plan before changing any assumptions.

| Scenario | Expected evidence |
|---|---|
| Stale nearer vs ready farther facility | Rank and explanation reconcile with independent formula, source age, arrival forecast and failure branch; no claim that this is actual hospital readiness |
| Unsuitable or unknown capability | Exclusion and stabilization/manual option; no invented eligibility |
| One bundle, two demo crews | One selected acceptance succeeds; other conflicts/fallback; retain DB evidence and T04 20-attempt test separately |
| Decline/timeout then alternate | Offer only, no destination change until crew authorizes; show server expiry |
| Capacity loss/forced diversion | At-risk state, explicit unconfirmed destination, no wait for software |
| Disconnect/reconnect | Stale screen then fresh authoritative snapshot; no live hold claim while disconnected |
| Arrival and handover | Separate recorded steps, one consumption, audit/event sequence; unconfirmed accounting exception tested separately |

## 3. P1 evaluation protocol (optional after P0)

Five policy comparators from v4: nearest regardless of capability (unsafe historical benchmark only, never crew option), nearest capable, nearest capable with confirmed readiness and same handshake/allocation rules, PranaRoute ETT, perfect-information idealized benchmark. Optional deadline-first ablation explicitly named; do not silently change objective. The confirmed-readiness comparator helps isolate incremental forecasting value; report coordination effects separately where possible. Oracle name does not imply proven optimum.

Target 1,000 synthetic incidents across eight facilities, 30-minute reporting pulses, 10% seeded report error (sensitivity 0–30%). These are hypotheses, not observational data. Predeclare pulse/penalty regimes and tuning/evaluation seed sets. Independent hidden environment generates readiness transitions and delayed/noisy reports; policies observe only permitted information except oracle. Same exogenous event stream per paired episode, separate occupancy and effects of each policy. Do not use one policy's resulting occupancy for another. Record generator version, seed, policy, scenario and configuration. Evaluate on held-out seeds; no cherry-picking or tuning on final evaluation runs.

| Metric | Required reporting convention |
|---|---|
| Time-to-treatment | Mean, median, p90 among completed cases; unresolved/failed counts separately with denominators and observation horizon |
| Deadline completion | Numerator and explicit denominator; report missing FMC/target and expired budgets separately; never withhold care |
| Wasted trips | Defined failed destination visits/transfer events per 100 eligible simulated cases; disclose counting rule |
| Duplicate allocations | Count invariant violations, distinct incidents and resources; any genuine double allocation blocks coordination claim |
| Acceptance latency | Request to response in synthetic server time; report timeouts separately |
| Calibration | Brier score and bins against independently generated verified readiness; state sample sizes and selection bias |
| Data age | Distribution of observation age at decision and arrival; missing/conflict counts |
| Paired differences | Same exogenous episodes; bootstrap whole episodes if correlated; record interval method and seed |

Proposed analysis details: define completion, failure, censoring, eligibility and deadline denominator before running; store raw episode summaries and aggregate separately; report absolute differences with units and uncertainty. Do not turn completed-case averages into all-patient estimates. Reliability feedback must deduplicate report/outcome and exclude inconclusive evidence/declines; compare r=1 and prior-only baseline. If full simulation is not completed, report deterministic fixture checks only, no invented charts.

## 4. Usability and resilience validation

Role rehearsal: dispatcher prefill, crew confirms invented pathway, reads reason/alternatives, selects destination, proceeds unconfirmed, hospital accepts/declines, crew resolves diversion, hospital confirms handover. Time synthetic intake from draft open to confirmed input; target under 20s, log sample count/device, failures and accessibility observations. Inspect large controls, visible labels and keyboard navigation; never test UI interaction by a driver in motion. Check disconnect, expiry, no-route and degraded UI explicitly. Conduct rehearsals without real patient details or external messaging.

## 5. Evidence bundle and review

Proposed `evidence/<commit-or-run-id>/` includes sanitized environment/version manifest, commands and exit codes, test reports, case matrix, fixture hashes, optional seed/config and metrics, screenshots/rehearsal recording clearly synthetic, risk/limitation notes and reviewer decision. Do not include secrets, cookies, raw clinical payload or real identifiers. If tests fail, retain failure output and retest references. Document which features are disabled, whether demo local/hosted, and exact state of optional features. See [TESTING_STRATEGY](TESTING_STRATEGY.md) and [RISK_REGISTER](RISK_REGISTER.md).

## 6. Before any real pilot — outside MVP

Require facility/dispatch agreements, verified capacity semantics and data provenance, clinician-approved pathways, staff usability assessment, privacy/retention/emergency-duty and medical-device classification review, security assessment, licensed route/traffic assets, messaging permissions and validated integration contracts. Applicable legal obligations, clinical guideline applicability and external provider status remain unverified in v4. Do not claim the deck's numerical impact targets have been demonstrated. A passing synthetic gate is not approval to use with patients.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 05 quality documentation; review before use |
