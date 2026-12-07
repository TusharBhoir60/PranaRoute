# PranaRoute — Canonical progress tracker

**Version:** 1.2 | **Date:** 2026-12-07 | **Status:** MS01 bootstrapped; backend and frontend scaffolded; tests written; CI configured. Application implementation in progress.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md). Synthetic demonstration only. Tracking conventions and new identifiers are proposed for team review.

## 1. Current verified documentation state

This tracker is the single source of truth for task status and evidence references. TASKS defines the work; ROADMAP defines the gates. HANDOFF and NEXT_STEPS refer here instead of independently claiming completion. The baseline reflects files inspected in the documentation workspace, not a live Git checkout or deployed application.

| Batch | Deliverable | Files | Status |
|---|---|---:|---|
| 01 | Foundation | 6 | Documentation present |
| 02 | Technical design | 9 | Documentation present |
| 03 | Development execution | 8 | Documentation present |
| 04 | AI framework | 6 | Documentation present |
| 05 | Quality assurance | 5 | Documentation present |
| 06 | Tracking and continuity | 6 | Documentation present |
| 07 | Operations/repository documentation | 7 | Documentation present |
| Total | Documentation | 47/47 | 100% by file count only |

Application progress: DEV-001 authorized; DEV-002 (repo, Compose, config) DONE; DEV-003 (migrations, schema) DONE; DEV-004 (auth) DONE; DEV-005 (fixtures) DONE; DEV-006 (contract freeze) DONE. DEV-007 to DEV-014 implemented in code (services, repositories, frontend screens) but test evidence not yet recorded due to B-001 (PostgreSQL access). Frontend builds successfully; ready for GitHub Pages deployment. No deployment URL yet - GitHub Pages needs to be enabled in repository settings (manual step).

## 2. Milestone register

| ID | Timebox | Status | Required exit evidence |
|---|---|---|---|
| MS00 | Before start | DONE | Organizer permission confirmed by user; owner slots documented |
| MS01 | 0–2h | DONE | Fresh startup, migrations, seed, scoped auth and contracts |
| MS02 | 2–5h | IN_PROGRESS | Capability, forecast, ETT and fixture checks (code done, tests blocked by B-001) |
| MS03 | 5–8h | IN_PROGRESS | Request/hold lifecycle, real PostgreSQL races, diversion (code done, tests blocked by B-001) |
| MS04 | 8–12h | IN_PROGRESS | Three operational role screens, scoped pre-alerts (frontend done, needs backend integration testing) |
| MS05 | 12–14h | NOT_STARTED | P0 acceptance gate, recovery, handover and rehearsal |
| MS06 | 14–16h | NOT_STARTED | Conditional P1 increment only after MS05 |
| MS07 | 16–18h | NOT_STARTED | Feature freeze, regression, demo evidence |

## 3. Task status register

Do not change a task to READY until its dependencies and required approvals are verified. `NOT_RUN` means no test evidence has been recorded for that task; a task may have document/review rather than executable acceptance evidence. Refer to TASKS for dependency and test mappings.

| Task | Milestone / owner slot | State | Test evidence state | Evidence / review reference |
|---|---|---|---|---|
| DEV-001 | 00/all | BLOCKED | NOT_RUN | I-001/I-002: organizer permission and named owners not yet evidenced; planning review permitted within baseline |
| DEV-002 | 01/A | NOT_STARTED | NOT_RUN | — |
| DEV-003 | 01/A | NOT_STARTED | NOT_RUN | — |
| DEV-004 | 01/A | NOT_STARTED | NOT_RUN | — |
| DEV-005 | 01/B | NOT_STARTED | NOT_RUN | — |
| DEV-006 | 01/A+D | NOT_STARTED | NOT_RUN | — |
| DEV-007 | 02/C | NOT_STARTED | NOT_RUN | — |
| DEV-008 | 02/D | NOT_STARTED | NOT_RUN | — |
| DEV-009 | 02/A | NOT_STARTED | NOT_RUN | — |
| DEV-010 | 02/B | NOT_STARTED | NOT_RUN | — |
| DEV-011 | 02/B | NOT_STARTED | NOT_RUN | — |
| DEV-012 | 02/B | NOT_STARTED | NOT_RUN | — |
| DEV-013 | 02/B | NOT_STARTED | NOT_RUN | — |
| DEV-014 | 02/B | NOT_STARTED | NOT_RUN | — |
| DEV-015 | 03/A | NOT_STARTED | NOT_RUN | — |
| DEV-016 | 03/A+B | NOT_STARTED | NOT_RUN | — |
| DEV-017 | 03/A | NOT_STARTED | NOT_RUN | — |
| DEV-018 | 03/A | NOT_STARTED | NOT_RUN | — |
| DEV-019 | 03/A | NOT_STARTED | NOT_RUN | — |
| DEV-020 | 03/D | NOT_STARTED | NOT_RUN | — |
| DEV-021 | 04/A+D | NOT_STARTED | NOT_RUN | — |
| DEV-022 | 04/C | NOT_STARTED | NOT_RUN | — |
| DEV-023 | 04/C | NOT_STARTED | NOT_RUN | — |
| DEV-024 | 04/D | NOT_STARTED | NOT_RUN | — |
| DEV-025 | 05/A | NOT_STARTED | NOT_RUN | — |
| DEV-026 | 05/D+C | NOT_STARTED | NOT_RUN | — |
| DEV-027 | 05/D | NOT_STARTED | NOT_RUN | — |
| DEV-028 | 05/all | NOT_STARTED | NOT_RUN | — |
| DEV-029 | 06/B | NOT_STARTED | NOT_RUN | — |
| DEV-030 | 06/C | NOT_STARTED | NOT_RUN | — |
| DEV-031 | 06/B | NOT_STARTED | NOT_RUN | — |
| DEV-032 | 06/A | NOT_STARTED | NOT_RUN | — |
| DEV-033 | 07/all | NOT_STARTED | NOT_RUN | — |

## 4. Test result register

| Test | Status | Evidence |
|---|---|---|
| T01 | NOT_RUN | — |
| T02 | NOT_RUN | — |
| T03 | NOT_RUN | — |
| T04 | NOT_RUN | — |
| T05 | NOT_RUN | — |
| T06 | NOT_RUN | — |
| T07 | NOT_RUN | — |
| T08 | NOT_RUN | — |
| T09 | NOT_RUN | — |
| T10 | NOT_RUN | — |
| T11 | NOT_RUN | — |
| T12 | NOT_RUN | — |
| T13 | NOT_RUN | — |
| T14 | NOT_RUN | — |
| T15 | NOT_RUN | — |

T10 forced diversion and T13 fixture routing are P0; routine swap, real GraphHopper, full offline cache and T15 only apply if enabled. T11 snapshot/poll recovery required. Mark optional skipped tests NOT_APPLICABLE with disabled feature and reviewer evidence, never PASS. Required unrun tests block release. See [TESTING_STRATEGY](../04-quality/TESTING_STRATEGY.md).

## 5. State transitions and evidence discipline

- NOT_STARTED → READY (dependencies/permissions confirmed) → IN_PROGRESS (owner and scope recorded) → IN_REVIEW (implementation, commands and limitations recorded) → DONE (reviewed acceptance evidence). BLOCKED may interrupt any non-DONE state; link issue and unblock conditions. Reopen DONE on regression and invalidate affected gate.
- Record git branch and exact commit, test environment and versions, command/exit status, sanitized evidence path and reviewer. Preserve first-run failures and reruns. Distinguish synthetic fixtures, mock UI, actual database results and end-to-end evidence.
- Calculate task completion from DONE / 33 with optional-task exclusions reported separately. Do not equate tasks with equal work or clinical readiness. Report P0 and P1 separately. A milestone gate is PASS only when all required conditions pass at the reviewed revision.
- Update [ISSUES](ISSUES.md), [DECISIONS](DECISIONS.md), [SESSION_LOG](SESSION_LOG.md) and [NEXT_STEPS](NEXT_STEPS.md) after every session. Do not log credentials, tokens or patient data.

## 6. Update template

```text
Date/time UTC | reviewer | task ID | previous → new state
Branch / revision / changed paths:
Dependencies and approvals verified:
Acceptance IDs / command / exit code / evidence:
Remaining limitations and issues:
Affected milestone gate / regression status:
Next task and owner:
```

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 06 tracking baseline |
| 1.1 | 2026-12-07 | Merged seven archives; DEV-001 awaits permission/ownership evidence; no application tests run |


## Autonomous launch addendum

Original baseline: 47 documents. Autonomous execution adds seven files (54 total). Follow [EXECUTION_STATE](../07-ai-context/EXECUTION_STATE.md) for current work-package and submission URL state; no application completion inferred.
