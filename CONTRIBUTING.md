# PranaRoute — Contribution guide

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed operations/repository documentation; application not verified.

**Authority:** [AGENTS](AGENTS.md), [CODING_STANDARDS](docs/03-development/CODING_STANDARDS.md), [GIT_WORKFLOW](docs/03-development/GIT_WORKFLOW.md), [TASKS](docs/03-development/TASKS.md), [SECURITY](SECURITY.md). These contribution conventions require team confirmation. Synthetic hackathon scope only.

## Before a contribution

1. Confirm organizer pre-build permissions and repository access with DEV-001. Do not write application code or publish pre-built work if not permitted. Planning tasks remain subject to event rules.
2. Read v4, relevant requirements, contracts, agent rules and [NEXT_STEPS](docs/06-tracking/NEXT_STEPS.md). Inspect actual Git status and existing files; do not assume a running repository from documentation.
3. Pick an authorized DEV task whose dependencies are satisfied; record owner, reviewer, allowed paths and test IDs. Resolve or log blockers in [ISSUES](docs/06-tracking/ISSUES.md).
4. Coordinate shared schema, migration, API DTO, event and policy changes with the contract owner. Do not let parallel agents edit the same shared contract independently.

## Ownership and reviews

| Slot | Primary responsibility | Review / backup |
|---|---|---|
| A | Backend, data and transactional allocation | D backup; D cross-review |
| B | Capability/ETT, fixtures, routing, simulation | A backup; review algorithm assumptions |
| C | Crew and dispatch interfaces | D backup; UI contract parity |
| D | Hospital UI, integration, testing and demo | C backup; A cross-review |

Actual assignments and integrator are pending. With three developers reduce optional routing/simulator work first, not safety tests. Agents are contributors under human review, not independent clinical or release authorities.

## Branch and commit discipline

Use short-lived task branches from the reviewed `main` when repository rules permit. Examples: `feat/dev-017-atomic-accept`, `docs/dev-006-api-contract`, `test/dev-016-capacity-race`. Commit example: `feat(coordination): allocate bundle atomically (DEV-017)`. Do not force-push, discard unrelated changes or stage entire directories containing secrets. Review staged diff and preserve lockfiles and matching migrations. Confirm remote/access before push. Keep PRs small enough to review within the 18-hour schedule.

## Technical contribution checklist

- Match reviewed versioned contracts and enforce role/object authorization on reads, writes, replay and event delivery.
- Use the documented lock order and post-wait expiry checks on every capacity writer; never allocate via Redis or partially grant bundles.
- Distinguish pending, offer, active, at-risk, expired and stale states. No optimistic hold, no fabricated route time or readiness, no automatic clinical decision.
- Maintain deterministic fixtures and source provenance; no real patient data, production keys or externally submitted clinical payloads.
- Test against a disposable DB; PostgreSQL contention tests cannot be replaced by SQLite tests. Run backend, frontend and contract checks applicable to the task.
- Review migrations and rollback strategy with data owner; no destructive rollback or reset without explicit isolated-target approval.
- Preserve accessibility, visible demo labels and manual coordination paths. No driver interaction while driving.
- If scope changes, record decision and review affected requirements, tests and documentation before merge. P1 only after MS05; freeze features at hour 16.

## Pull request and handoff template

```text
Title / DEV-ID / MS-ID:
Owner and reviewer:
FR/NFR / module / T-case references:
Changes and excluded work:
Contract, migration, privacy and fixture impact:
Commands actually run / environment / exit codes / evidence:
Unrun or failed checks and why:
Safety invariants reviewed:
Rollback / feature flag / known limitations:
Decision or issue links:
Next task and remaining blocker:
```

Review the diff, reproduce the relevant tests where possible, and require peer review for authorization, transactional capacity, expiry, migrations and privacy. Reject changes that weaken a required test or simulate success in place of an authoritative server response. A passing test does not authorize real deployment.

## Documentation, evidence and reporting

Update [PROGRESS](docs/06-tracking/PROGRESS.md), [DECISIONS](docs/06-tracking/DECISIONS.md), [ISSUES](docs/06-tracking/ISSUES.md), [SESSION_LOG](docs/06-tracking/SESSION_LOG.md), [NEXT_STEPS](docs/06-tracking/NEXT_STEPS.md) and [HANDOFF](docs/07-ai-context/HANDOFF.md) as applicable. Use actual evidence and the established task statuses; do not equate writing code with DONE. Keep the changelog separate from the test record. Report security vulnerabilities through the private team-designated channel; never publish exploit details with secrets or clinical records. No license grant or contributor agreement is implied; confirm project ownership and third-party licenses before distributing.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 07 documentation; no runtime evidence claimed |
