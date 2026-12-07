# PranaRoute — Demonstration and rehearsal script

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed operations/repository documentation; application not verified.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [DATA_AND_SIMULATION](../02-design/DATA_AND_SIMULATION.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md), [ROADMAP](../03-development/ROADMAP.md). Proposed run-of-show; no actual demo or test execution is claimed. Synthetic inputs and results only.

## 1. Demo objective and setup

Demonstrate why a suitable, ready hospital can be preferable to a nearer one, how hospital acknowledgement plus transactional resource allocation prevents conflicting holds, and how crew-led fallback works. Show that transport is not blocked, offers do not reserve resources, and reconnect obtains server truth. Do not promise clinical savings or live bed availability. Use a local-first scenario with eight invented profiles A–H, two crew accounts, dispatcher and facility-scoped hospital accounts. Prepare separate browser profiles; no real patient data or real ambulance movement.

Prerequisites: verified demo build and isolated DB; actual role accounts; baseline seed and separately prepared capacity-one contention fixture; fixture/clock provenance; known server timestamps; tested snapshot recovery; relevant P0 gates passed for a full successful-demo claim. If tests remain blocked, present the limited tested subset and clearly identify missing functionality. Save actual commit and acceptance evidence before rehearsal. See [DEPLOYMENT_GUIDE](DEPLOYMENT_GUIDE.md).

| Profile | Synthetic state in baseline fixture | Demonstration use |
|---|---|---|
| A | capable, older open report, one bundle | stale readiness and contention |
| B | capable, recently open, two bundles | alternative / ETT preference |
| C / D | missing / unknown staffed capability | exclusions |
| E | confirmed full | cannot allocate |
| F | closure prevents route | unavailable or explicit fixture detour |
| G | stabilization only | manual clinician-directed pathway |
| H | conflicting or stale report | request verification |

Use the distinct numeric ETT fixture and contention scenario if baseline ranking prefers B. Do not silently alter baseline capacity or pretend both crews independently ranked A first. An authorized crew may explicitly choose A for the contention fixture. The chosen scenario and reset operation must be visible and labeled.

## 2. Main walkthrough (proposed 6–8 minute presentation, adapt to actual event rules)

| Step | Presenter action | Expected evidence / test trace |
|---|---|---|
| 1 | Show demo banner and explain synthetic scenario; dispatch pre-fills incident for crew A | CREATED, assigned actor, no real identity; T14 |
| 2 | Crew confirms invented pathway/acuity and ranks | C/D excluded, unknown not verified, quality and ETA/ETT explanation; T01–03 |
| 3 | Show illustrative A vs B comparison | Synthetic A 34.25 min, B 21.25 min for documented 45-minute additional failure delay; not empirical saving |
| 4 | Switch to the labeled capacity-one contention fixture (or documented prepared state); crew A and B select A, both request, transport state may proceed | Two distinct incidents and pending requests, no hold on request creation; T09 |
| 5 | Facility A accepts requests through separate concurrent test/controlled actions | One ACCEPTED_HELD with full bundle, other CAPACITY_CONFLICT or no hold; T04–06 evidence separate |
| 6 | Revalidate B for unsuccessful crew; hospital B accepts alternate | ACCEPTED_OFFER, hold null; selected destination unchanged; T09 |
| 7 | Crew confirms B; server allocates only if bundle still available | revised destination and one valid hold, or conflict and explicit unconfirmed fallback |
| 8 | Inject documented synthetic capacity loss or forced-diversion scenario | at-risk warning, crew-authorized immediate unconfirmed switch, no false guarantee; T07/T10a |
| 9 | Disconnect/reconnect one role view using safe local browser network control | stale banner and timestamp then snapshot/poll restoration; T11a |
| 10 | Record arrival and authorized hospital handover for a valid held incident | ARRIVED then HANDED_OVER, consumed hold and exactly-once accounting; T08/T14 |
| 11 | Show minimized event/audit timeline and sanitized test evidence | committed sequence, scoped permissions, no patient identifiers; T12/T14 |

If step 8 needs a separate fixture to preserve a valid held incident for step 10, announce the reset or use the other incident. Do not claim every scenario happened in one uninterrupted incident. Avoid racing two browser clicks as the only evidence of atomicity: show the separately executed real PostgreSQL 20-contender T04 result (one successful active hold) only when it exists. Capture capacity-two and missing-resource T05 evidence separately. A UI conflict alone cannot prove concurrency correctness.

## 3. Negative-case rehearsal

| Scenario | Expected behavior |
|---|---|
| No verified suitable hospital | Manual/stabilization path; no fabricated recommendation |
| Full resource / unavailable route | No new hold; no fake ETA; explicit escalation |
| Pending request reaches 60s | server closes it; no late acceptance; destination unchanged until crew acts |
| Duplicate accept / handover | one stored logical result, no duplicate allocation or consumption |
| Hospital opens other facility request | denied even with known URL; no data leak |
| Database disconnected | no confirmed new allocation; unconfirmed and manual path |
| Capacity falls below active obligations | at-risk flag and block new holds, reconcile rather than invent free resources |

Exercise expiry with real server time or documented test clock in isolated tests; do not manipulate browser clock to imply server expiry. Ensure active demo holds are fresh at start. Verify stale status after refresh/reconnect. For optional ordinary swap test T10b show old valid hold retained on failed alternate allocation; do not demonstrate this if not implemented.

## 4. Optional enhancements (P1 only)

After MS05 passes, choose at most a passing route/flood demonstration or reproducible replay report based on time. Show actual GraphHopper route evidence only if graph, license and T13b validated; otherwise label fixture closure. For simulator, compare five policies with independent occupancy and common exogenous seeds, explicitly separate unsafe nearest comparator from crew choices. Report completed-case times with denominators, unresolved counts, duplicate allocations and calibration only if computed. No fabricated 1,000-run charts, 33% treatment improvement or 50% transfer reduction. Deterministic A/B calculation is an illustration, not study evidence.

## 5. Rehearsal record and backup

Record actual presenter, commit, fixture/seed and scenario version, demo timestamp, environment and completed/blocked steps; exact test commands and pass/fail/unrun evidence, optional feature flags, limitations and reviewer. Save local screenshots or recorded walkthrough only after a successful run; label recording date and build. Do not record secrets, unrelated browser data or real clinical fields. Prepare offline copy of slides, schematic and synthetic fixture outputs as fallback. If live demo fails, state the failure, use saved verified evidence for the demonstrated build and avoid pretending it is live. If no evidence exists, show planned workflow as design only.

Stop presentation of any affected functionality if authorization leaks, false hold confirmation, duplicate capacity allocation or real-data ingestion occur. Preserve sanitized evidence and notify owner. Disable unstable optional features and recheck P0 rather than bypass safeguards. Use [TROUBLESHOOTING](TROUBLESHOOTING.md).

## 6. Suggested conclusion

PranaRoute proposes readiness-aware destination ranking and transactional, hospital-confirmed coordination. The demo can establish specified software behavior under synthetic scenarios only. It does not establish clinical effectiveness, real hospital readiness, production security or regulatory compliance. Future pilots need the agreements and sign-offs in [FUTURE_SCOPE](../06-tracking/FUTURE_SCOPE.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 07 documentation; no runtime evidence claimed |
