# PranaRoute — Development guide

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed execution specification; not implementation evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md) (v4), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md). Batch 01–02 technical contracts control behavior. Execution IDs, branch names, task estimates and commands below are proposed team conventions. Synthetic demonstration only; check organizer pre-build permissions before implementation.

## 1. Working agreement

Deliver the local synthetic intake-to-handover path, not a production ambulance product. The 18-hour event clock starts only when authorized. A/B/C/D are ownership slots, not assigned individuals. Confirm event rules, staffing, hardware and version/contract decisions first. Do not generate event-prohibited implementation in advance. Read the foundation and technical documents before touching code. Never import another project's schemas or code without review.

### Read order

1. [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md), requirements and constraints: scope and safety.
2. [SYSTEM_ARCHITECTURE](../02-design/SYSTEM_ARCHITECTURE.md), [DATABASE_SCHEMA](../02-design/DATABASE_SCHEMA.md), [API_SPECIFICATIONS](../02-design/API_SPECIFICATIONS.md): authoritative boundaries.
3. [ALGORITHM_DESIGN](../02-design/ALGORITHM_DESIGN.md), [DATA_FLOW](../02-design/DATA_FLOW.md), [UI_UX_SPECIFICATIONS](../02-design/UI_UX_SPECIFICATIONS.md), [DATA_AND_SIMULATION](../02-design/DATA_AND_SIMULATION.md): domain behavior.
4. [ROADMAP](ROADMAP.md), [TASKS](TASKS.md), [IMPLEMENTATION_PLAN](IMPLEMENTATION_PLAN.md): next eligible task; then environment and Git guides. Future AGENTS.md and progress files must be reconciled when created, not presumed present.

## 2. Session procedure

- Inspect repository status and current branch, prior test evidence and dependency state. Identify the smallest unblocked P0 task; read its FR/NFR, M and T references.
- Record task ID, scope, proposed files, dependencies, owner and explicit acceptance criteria. Ask the contract owner before changing schemas, event names or policy semantics. Review-only planning may proceed when event permissions are uncertain; coding may not.
- Create a short-lived branch, implement tests alongside changes, use synthetic fixtures and deterministic clocks. For every mutation check role, object, version, idempotency and transaction ownership. Keep network calls outside capacity transactions.
- Run targeted tests, then affected integration tests and build. Database concurrency must run on real PostgreSQL, not SQLite. Record command, environment, revision, exit status and exact failures; report unrun tests as such.
- Review the diff for secrets, direct identifiers, scope creep, migration safety, stale-data behavior and cross-contract compatibility. Merge only after review and tests applicable to the task. Update task status and evidence. Leave an explicit handoff even if incomplete.

## 3. Team / AI-agent allocation

| Slot | Lead | Backup | Parallel lane |
|---|---|---|---|
| A | Backend/data, incident and allocation | D | M01–03, M07–08 |
| B | Ranking, route fixtures, readiness | A | M04–06, M14; M15 optional |
| C | Crew/dispatch web | D | M11–12; M16 optional |
| D | Hospital web, event/privacy integration, test coordination | C for web; A for backend | M09–10, M13 |

Three-person fallback: combine C/D web work and explicitly assign event/privacy testing to A or B; cut all P1 before compressing safety tests. Nominate one integrator and contract owner. Use the v4 OpenCode allocation as a suggestion (Nemotron planning/review, MiniMax backend, GLM frontend, Mistral independent review); validate actual model availability and permissions, and do not assume performance. No secrets or clinical payloads to external models. Agents must not concurrently edit shared contracts or migrations.

## 4. Definition of ready / done

Ready means dependencies merged or mock contract frozen, owner assigned, acceptance assertions written, and relevant open decisions resolved. Done means code reviewed, applicable tests passed with evidence, contracts/documentation updated, no known critical regression, and merged commit identified. A passing unit test is not an integrated demo or clinical validation. Blocked work remains blocked; mock results cannot be marked as real DB results.

## 5. Safety stop rules

Stop release for duplicate or partial allocation, late acceptance allocating, expired hold revival, wrong-facility data exposure, automatic destination change, invented route/readiness, or failure to distinguish unconfirmed from held. Preserve clinician-directed travel; when unavailable show manual coordination. Redis optional, PostgreSQL authoritative. If a P0 gate fails, cut P1 and report failure, not a false green.

## 6. Handoff template

```text
Task / owner / branch / commit:
FR, NFR, M, T IDs:
Changed paths and contract/migration impact:
Commands executed / exit codes / evidence paths:
Acceptance assertions passed / failed / unrun:
Known limitations and rollback:
Next task and blockers:
```

See [CODING_STANDARDS](CODING_STANDARDS.md), [GIT_WORKFLOW](GIT_WORKFLOW.md), [ENVIRONMENT_SETUP](ENVIRONMENT_SETUP.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 03 execution plan; no code or test execution claimed |
