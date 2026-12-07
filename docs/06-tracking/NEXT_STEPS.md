# PranaRoute — Immediate continuation plan

**Version:** 1.1 | **Date:** 2026-12-07 | **Status:** Initial tracking baseline; application implementation unverified.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md). Synthetic demonstration only. Tracking conventions and new identifiers are proposed for team review.

## Autonomous launch (current)

Use [MASTER_PROMPT](../07-ai-context/MASTER_PROMPT.md) and [EXECUTION_STATE](../07-ai-context/EXECUTION_STATE.md) instead of the legacy single-task prompt below. DEV-001 authorization still applies; when accepted, execute dependency-ready packages continuously with Git PR gates and early public preview. Prior 47 documents plus seven new policy files = 54; no application work verified.

## 1. Current checkpoint

All seven original documentation archives have been merged and 47 distinct Markdown paths verified; the autonomous launch adds seven files. The next engineering gate is MS00 / DEV-001. Its acceptance is blocked on unverified organizer authorization and ownership (I-001/I-002); planning and clarification are the next actions. No application code or tests have been verified. DEV-002 must not begin until the gate is accepted. See [PROGRESS](PROGRESS.md) for canonical state.

## 2. MS00 evidence collection checklist

Complete with actual evidence, not assumptions. Record the relevant decision/issue IDs in DECISIONS and ISSUES.

| Evidence | Required input | State |
|---|---|---|
| DEC-001 / I-001 | Organizer rule or written clarification; permitted scope and timing | Pending |
| DEC-002 / I-002 | Named owners and backups for A–D; migration and contract owner | Pending |
| DEC-003 / I-003 | Actual OS, Git, Docker/Compose, Python, Node and npm versions; disk/memory availability | Pending |
| DEC-004 / I-004 | Synthetic-only ruleset and fixture review; no clinical protocol approval implied | Pending |
| DEC-005/006 | Auth and contract review owners; schedule freeze before dependent implementation | Pending |

Read-only local checks (run on each development machine; record failures as well as successes):

```sh
git --version
docker version
docker compose version
python --version
node --version
npm --version
```

If an existing repository is available, inspect `git status --short --branch` and `git log -1 --oneline` from its root. Preserve existing work; do not initialize a nested repository, overwrite user files, or push without authorization. The integrated archive is documentation only, not a live repository.

## 3. First engineering work packet — DEV-001 / MS00

**Mode:** planning/review only until organizer permits implementation. **Owner:** all; designate a coordinator. **Dependencies:** none in task graph; actual event and team context required. **Output:** documented authorization, owner matrix and unresolved-decision checklist, with review evidence. **Acceptance:** C10/C14 satisfied for the permitted scope; DEC-001/002 and I-001/002 resolved or remaining blockers clearly recorded.

1. Verify organizer rules and exactly which pre-build work is allowed. If unclear, request organizer clarification; do not implement application code.
2. Confirm A (backend/data), B (ranking/routes/fixtures), C (crew/dispatch UI), D (hospital UI/integration/tests), and backups. For three developers, cut simulator UI and full routing first. Assign shared migration/DTO/event owner.
3. Review v4, ADR-01–09, constraints, T01–15 and pending decision register. Record disagreements with impact and reviewer; do not silently resolve clinical or safety choices.
4. Review actual development machines, tools and dependency compatibility when available. Confirm synthetic fixture rule version and schedule contract freeze. Never use real patient data to test.
5. Update PROGRESS, DECISIONS, ISSUES, SESSION_LOG and HANDOFF as applicable. If DEV-001 is accepted, advance to DEV-002; otherwise mark BLOCKED with evidence and smallest next action.

## 4. First authorized build sequence

| Order | Work | Gate / dependencies |
|---|---|---|
| 1 | DEV-002 environment/repository scaffold | DEV-001 accepted; pins and service choices reviewed |
| 2 | DEV-003 migration foundation and DEV-006 contract freeze | DEV-002; shared owner and review |
| 3 | DEV-004 auth and DEV-005 synthetic seed | DEV-003; auth and fixture decisions resolved |
| 4 | DEV-007/008 mock role UIs | DEV-006; clear mock labels |
| 5 | DEV-009–014 incident, readiness, route and ranking | Follow TASKS dependency order, T01–03/T13 |
| 6 | DEV-015–020 request, allocation, fallback and events | Review finite cap, offers, lock protocol, reconciliation; T04–10 |
| 7 | DEV-021–028 integration, handover, recovery, privacy and acceptance | MS05 P0 gate; all required tests |
| 8 | DEV-029–032 optional increments then DEV-033 freeze | P0 passed; optional work only if time remains |

The table is a work-packet summary, not a replacement for exact dependencies in TASKS. DEV-020 may progress in parallel after its prerequisites; every state-changing service must integrate transactional outbox before gate. Never parallelize conflicting migrations or contract edits without designated ownership.

## 5. Ready-to-use agent task prompt

```text
Mode: PLAN/REVIEW. Read AGENTS.md, docs/01-planning/MASTER_PLAN.md,
docs/03-development/TASKS.md, docs/06-tracking/{PROGRESS,DECISIONS,ISSUES,NEXT_STEPS}.md.
Work only on DEV-001 / MS00. Do not modify application code.
Identify organizer authorization evidence, owner gaps, dependency/tooling checks,
contract decisions and acceptance evidence. Distinguish facts from proposals.
Do not invent approvals, model availability, clinical protocols or test results.
Return a bounded checklist, unresolved decisions, issue references and next task
eligibility. Update tracking only with confirmed evidence; preserve user edits.
```

For subsequent build packets use [PROMPT_LIBRARY](../07-ai-context/PROMPT_LIBRARY.md) and [IMPLEMENTATION_PLAN](../03-development/IMPLEMENTATION_PLAN.md). P0 tests and authorized workflow take precedence over visual polish or optional routing/simulation.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 06 tracking baseline |
| 1.1 | 2026-12-07 | All batches integrated; resume at DEV-001 with evidence checklist |
