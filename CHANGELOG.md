# PranaRoute — Change history

**Version:** 1.1 | **Date:** 2026-12-07 | **Status:** Proposed operations/repository documentation; application not verified.

**Authority:** [PROGRESS](docs/06-tracking/PROGRESS.md), [DECISIONS](docs/06-tracking/DECISIONS.md), [GIT_WORKFLOW](docs/03-development/GIT_WORKFLOW.md). Documentation versions and software releases are separate. This record is based on the documentation packages, not Git tags or deployment history.

## [Documentation 1.0] — 2026-12-07

### Added — final Batch 07

- Root README, changelog and contribution guide.
- Local-first deployment and recovery runbook, role-specific user guide, deterministic demo script and troubleshooting matrix.
- Explicit operational preconditions, stop conditions and evidence checklist; no runtime success claims.

### Prior documentation batches (same planning baseline)

| Batch | Added | Count |
|---|---|---:|
| 01 | Project foundation; v4 controlling master plan; scope/requirements/constraints/feasibility | 6 |
| 02 | Architecture, stack, modules, schema, API, algorithms, data flow, UI, synthetic data design | 9 |
| 03 | Development guide, roadmap, implementation plan, 33 DEV tasks, coding standards, repo/environment/Git | 8 |
| 04 | AGENTS and five AI-context documents | 6 |
| 05 | Testing, acceptance, validation, risk register and SECURITY | 5 |
| 06 | Progress, decisions, issues, session log, next steps, future scope | 6 |
| 07 | Operations and repository documentation | 7 |
| Total | Documentation files when merged | 47 |

### Baseline design changes relative to original presentation (not implemented)

- PostgreSQL transaction authority replaces original Redis-only bed locking; resource bundles replace universal ICU allocation.
- Hospital acknowledgement precedes confirmed holds; alternate offers and crew destination confirmation are separate.
- Arrival-time readiness forecast and explicit ETT success/failure branches replace simplistic nearest routing.
- Fixture provider becomes P0; GraphHopper and route caching conditional P1; real partner integrations later.
- Synthetic-only pre-alerts and object-level permissions; no claim of clinical efficacy, real bed availability or legal compliance.

These changes are already established in [MASTER_PLAN](docs/01-planning/MASTER_PLAN.md), not new Batch 07 domain decisions.

## [Application — unreleased]

No verified source commit, running deployment, passing test suite, published release, runtime change or completed implementation task is recorded in this documentation package. Proposed tags `demo-p0-v0.1` and `demo-v0.1.0` must not be created or claimed until their gates actually pass. Do not treat documentation 1.0 as software 1.0.

## Future entry procedure

Maintain an Unreleased section for implemented and reviewed changes only. For each entry include DEV/MS IDs, relevant requirement/test IDs, commit/PR reference, contract or migration impact, test evidence, known limitations and any operator action. Categories: Added, Changed, Fixed, Removed, Security, Migration, Known limitations. Security details may need restricted evidence rather than public disclosure. Never publish secrets or clinical payloads.

```text
Release / date / exact commit:
Scope and approved feature flags:
Added / Changed / Fixed / Security:
Migration, configuration or data compatibility notes:
Acceptance and regression evidence:
Known limitations / blocked or unrun tests:
Reviewer and rollback decision:
```

The integrated documentation 1.1 package contains 47/47 files and refreshed tracking and handoff records. DEV-001 awaits permission and ownership evidence; no application tasks or tests are recorded as passed. Do not rewrite previous histories or create fictitious timestamps for implementation.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 07 documentation; no runtime evidence claimed |
| 1.1 | 2026-12-07 | Documentation-only integration and MS00 continuation checkpoint |
