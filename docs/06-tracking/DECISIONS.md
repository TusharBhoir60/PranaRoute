# PranaRoute — Architecture and engineering decision register

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Initial tracking baseline; application implementation unverified.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md). Synthetic demonstration only. Tracking conventions and new identifiers are proposed for team review.

## 1. Decision hierarchy

v4 is the proposed controlling engineering baseline; it supersedes conflicting original presentation claims. Batch 02 expands that baseline with reviewable contracts. This register indexes decisions; it does not replace architecture, database, API or clinical-safety documents. Team approval, named decision owners and actual review dates are not yet recorded. No decision here is a clinical protocol approval.

## 2. Existing architecture decision records

The nine IDs below are carried forward verbatim from [SYSTEM_ARCHITECTURE](../02-design/SYSTEM_ARCHITECTURE.md). ADR-01–08 reflect baseline choices or refinements; ADR-09 is a proposed implementation detail. All require team review before contract freeze.

| ID | Decision | Reason / rejected alternative |
|---|---|---|
| ADR-01 | Modular monolith | 18-hour timebox; microservices add failure modes |
| ADR-02 | PostgreSQL transactions and row locks | All-or-nothing bundles; Redis TTL locks cannot be second authority |
| ADR-03 | Fixture-first routing | Repeatable tests without API credentials; GraphHopper optional |
| ADR-04 | REST mutations, event notifications and snapshot recovery | WS delivery is not truth; polling works without Redis |
| ADR-05 | Separate destination, incident, request and hold state | No candidate, offer or cached record is a confirmed hold |
| ADR-06 | Versioned, explainable heuristic ranking | No opaque ML or autonomous medical diagnosis |
| ADR-07 | Seeded scoped accounts and explicit allowlists | Avoid global broadcasts and cross-hospital disclosure |
| ADR-08 | Local schematic first | Map data/license/provider availability cannot block P0 |
| ADR-09 | Per-incident event sequencing and scoped hospital snapshot refresh | Proposed simple recovery model; avoids exposing other facilities' event history |

## 3. Baseline invariants (do not relax during implementation)

| Reference | Binding interpretation within v4 design | Verification |
|---|---|---|
| C01/C02/C12 | Synthetic-only, clinician-entered pathway, no autonomous diagnosis or destination change, no waiting for software | T01/T09/T10/T14 |
| C03/C04/C05 | Distinguish forecasts/offers/holds; all-or-nothing PostgreSQL allocation; capacity loss flagged | T02/T04–08 |
| C06/C07/C08 | Stale state marked; unavailable routes explicit; authorized map assets | T11/T13 |
| C09/C13 | Scoped access, minimal payload, no payment-based exclusion | T01/T12 |
| C10/C11/C14 | P0-first, fixture-first, confirm event rules | MS00/MS05 |

## 4. Pending decision register

DEC IDs are new tracking references, separate from ADRs. Candidate choices are not approved defaults; resolve via relevant owner and reviewer. Blocked features and evidence are in [ISSUES](ISSUES.md).

| ID | Decision needed | Candidate / existing proposal | Owner slot | Resolve before | Issue |
|---|---|---|---|---|---|
| DEC-001 | Organizer pre-build rules | Written confirmation; no prohibited coding | All | DEV-001 | I-001 |
| DEC-002 | Owners and contract authority | A–D lanes; one owner for migrations and contracts | All | DEV-001 | I-002 |
| DEC-003 | Dependency pins and machine capacity | Proposed Python 3.12, PostgreSQL 16, Node 22; verify actual versions | A/D | DEV-002 | I-003 |
| DEC-004 | Synthetic rules and fixture assumptions | One clinician-entered suspected-STEMI logistics pathway; versioned invented bundle | A/B | DEV-005/006 | I-004 |
| DEC-005 | Auth/session and CSRF | Same-origin, seeded scoped demo accounts; choose mechanism and revocation | A/D | DEV-004/006 | I-005 |
| DEC-006 | Freeze API/event/schema contract | Review DTOs, sequencing, revision, idempotency and error mapping | A/D | DEV-006 | I-006 |
| DEC-007 | Finite hold cap and renewal authority | 60s request; initial max(20m, ETA+10m) subject to approved finite cap; no heartbeat renewal | A/All | DEV-015/017 | I-007 |
| DEC-008 | Alternate offer TTL and invalidation | Offer not hold; define expiry, revision and privacy | A/D | DEV-015/017 | I-007 |
| DEC-009 | Capacity reconciliation and unconfirmed handover | No invented decrement; explicit exception/at-risk accounting and authorized resolution | A/D | DEV-016/025 | I-008 |
| DEC-010 | Replay retention, abandonment and purge | Scoped events and synthetic 24h clinical payload exercise; define backup/cache treatment | A/D | DEV-020/027 | I-009 |
| DEC-011 | P1 route and map assets | Local schematic until authorization, version and benchmark confirmed | B/C | DEV-029/030 | I-010 |
| DEC-012 | Evaluation policy and independent scenarios | Separate tuning/evaluation seeds, comparator parity, report failures | B | DEV-031 | I-011 |

All twelve DEC entries are PENDING. Do not use this list to override requirements or invent missing values. If the team changes a baseline, record explicit supersession, impacted FR/NFR/C/T IDs, migration/contract impact and regression plan before implementation.

## 5. Decision record template

```text
ID / title / status (PROPOSED, APPROVED, REJECTED, SUPERSEDED):
Date / owner / approving reviewer / evidence reference:
Context and affected requirements / tasks / tests:
Options considered (including no change):
Chosen option and rationale:
Consequences, safety/privacy risks and tradeoffs:
Exact contract/config changes and rollout/rollback:
Verification evidence and review deadline:
Supersedes / superseded by:
```

Do not mark an ADR approved merely because it is included in a Markdown file. Preserve old decisions and link revisions. Consult [CONSTRAINTS](../01-planning/CONSTRAINTS.md) and [IMPLEMENTATION_RULES](../07-ai-context/IMPLEMENTATION_RULES.md) for non-negotiable restrictions.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 06 tracking baseline |
