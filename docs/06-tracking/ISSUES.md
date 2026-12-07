# PranaRoute — Open issues and blocker register

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Initial tracking baseline; application implementation unverified.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md). Synthetic demonstration only. Tracking conventions and new identifiers are proposed for team review.

## 1. Initial register

These are known unresolved planning decisions, evidence gaps or external dependencies derived from v4 and Batches 01–05. They are not observed software defects. All rows are OPEN; named owners, reproduction evidence and actual deadlines are not yet available. P0 blocks the indicated task or release gate, P1 blocks only the optional feature, P2 blocks real-pilot work. The P0/P1/P2 labels here express blocking scope, not medical severity. See [RISK_REGISTER](../04-quality/RISK_REGISTER.md) for prospective risks.

| ID | Priority | Issue / missing evidence | Owner slot | Blocks | Closure evidence |
|---|---|---|---|---|---|
| I-001 | P0 | Organizer permissions unconfirmed | All | MS00 / DEV-001 | Written event rules and allowed preparation recorded |
| I-002 | P0 | Named team and backup owners unassigned | All | MS00 / DEV-001 | Owner matrix and shared-contract reviewer agreed |
| I-003 | P0 | Local hardware, toolchain and exact pins unverified | A/D | DEV-002 | Tool versions, local bootstrap and pinned dependency evidence |
| I-004 | P0 | Fixture bundle and synthetic ruleset assumptions awaiting agreement | A/B | DEV-005/006 | Versioned rules, fictional provenance, expected scenario outputs reviewed |
| I-005 | P0 | Demo authentication/session/CSRF contract not frozen | A/D | DEV-004/006 | Threat/authorization review; T12 test plan and contract |
| I-006 | P0 | Shared API/event/database contracts need team freeze | A/D | DEV-006, parallel integration | Approved schema revision and examples with parity review |
| I-007 | P0 | Finite hold cap, renewal and offer-expiry policy unresolved | A | DEV-015/017/018 | Approved bounded policy and T06/T08/T09 boundary cases |
| I-008 | P0 | Capacity reconciliation and unconfirmed handover accounting require review | A/D | DEV-016/025 | Defined count semantics, exception and reconciliation tests T07/T08/T14 |
| I-009 | P0 | Retention, abandoned incident, event replay and backup handling incomplete | A/D | DEV-020/027, MS05 | Reviewed synthetic purge exercise, cache/log checks and replay contract |
| I-010 | P1 | Map license, local assets, routing benchmark and phone testing unverified | B/C | DEV-029/030 | License/provenance, closure tests and device evidence; otherwise disable P1 |
| I-011 | P1 | Simulation truth generation, held-out seeds and metrics not executed | B | DEV-031 | Reproducible scenarios, independent policy state, T15 evidence |
| I-012 | P0 gate | No observed PostgreSQL contention or end-to-end test results | A/D | MS05/MS07 | Required T01–T14 evidence at reviewed commit, T10/T13 scoped as defined |
| I-013 | P2 | Real hospital/dispatch agreements and verified feed semantics absent | Future owner | Real pilot | Signed agreements and authorized verified integrations |
| I-014 | P2 | Clinical sign-off, legal/regulatory classification, security and privacy review absent | Future owner | Real pilot | Qualified reviews, approved protocols and operational responsibilities |
| I-015 | P2 | Original v3 36-row constraint register not independently re-extracted | All | Full historical traceability | Original source reviewed and reconciled without altering v4 baseline |

I-015 does not block synthetic P0 if the team accepts the v4 reconciled constraint register. No real-pilot permission can be inferred from closing demo issues. An unresolved P0 issue blocks the affected work, not necessarily independent permitted planning tasks.

## 2. Workflow

OPEN → TRIAGED → IN_PROGRESS → IN_REVIEW → RESOLVED. Use BLOCKED when an external dependency prevents resolution. REOPEN if evidence invalidated. DEFERRED only with explicit scope, rationale, reviewer and revisit condition; never defer an essential safety invariant to make the demo pass. Link task IDs and ADR/DEC references, not duplicate their status tables.

If a defect violates atomic allocation, authorization, stale-state handling or synthetic-only boundaries, stop the affected path, preserve sanitized evidence, notify the owner, and mark affected tests FAIL or BLOCKED. No bypass of auth/transactions; no live data to debug. Disable unstable P1 features and rerun P0. See [SECURITY](../../SECURITY.md) for disclosure and containment.

## 3. New issue template

```text
Issue ID / title / type (defect, decision, dependency, evidence gap):
Priority / state / discovered at UTC / owner / reviewer:
Affected tasks, requirements, tests, milestones and risks:
Environment, branch, revision, feature flags (sanitized):
Reproduction / expected / actual (for defects):
Evidence path and impact:
Workaround (must preserve invariants):
Next action / blocked dependency / closure criteria:
Resolution and regression evidence / approval:
```

Track due milestone instead of invented dates. Never close based solely on a promise. Record rejected fixes and uncertain root causes honestly.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 06 tracking baseline |
