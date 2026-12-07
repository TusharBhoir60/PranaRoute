# AGENTS.md — PranaRoute repository instructions

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed team instructions; review before coding.

## Mission and hard scope

PranaRoute is an 18-hour, local-first, synthetic emergency logistics demonstration for 3–4 developers. It is not a clinical product. Never diagnose, prescribe, infer instability or claim verified clinical effectiveness. A trained crew chooses the destination; the software must never delay necessary care or transport. No real patient data, real dispatch or live hospital capacity. Every UI must show demo mode. Do not implement before organizer permission is recorded (DEV-001). Planning-only work is allowed subject to event rules.

## Read before changing anything

1. [Project context](docs/07-ai-context/PROJECT_CONTEXT.md), [v4 master plan](docs/01-planning/MASTER_PLAN.md), [scope](docs/01-planning/PROJECT_SCOPE.md), [requirements](docs/01-planning/REQUIREMENTS.md), [constraints](docs/01-planning/CONSTRAINTS.md).
2. [Architecture](docs/02-design/SYSTEM_ARCHITECTURE.md), [database](docs/02-design/DATABASE_SCHEMA.md), [API](docs/02-design/API_SPECIFICATIONS.md), [algorithms](docs/02-design/ALGORITHM_DESIGN.md), relevant module and UI/data specifications.
3. [Roadmap](docs/03-development/ROADMAP.md), [task backlog](docs/03-development/TASKS.md), [implementation plan](docs/03-development/IMPLEMENTATION_PLAN.md), [coding standards](docs/03-development/CODING_STANDARDS.md).
4. [AI instructions](docs/07-ai-context/AI_INSTRUCTIONS.md), [implementation rules](docs/07-ai-context/IMPLEMENTATION_RULES.md), [handoff](docs/07-ai-context/HANDOFF.md). If tracking documents exist, inspect them and compare with actual repository state. Do not invent progress if absent.

The v4 master plan controls safety, scope and domain semantics. Reviewed technical contracts refine it; execution documents schedule work. If conflicts or unresolved design choices affect the task, surface them with exact paths and ask the designated contract owner. Do not silently choose a new contract or treat a model's output as approval. Historical Redis bed locks in the original presentation are superseded.

## Non-negotiable engineering invariants

- PostgreSQL is the sole capacity/coordination authority; Redis optional cache/pub-sub only. No DB → no confirmed allocation. Real PostgreSQL concurrency tests, not SQLite substitutes.
- An authenticated hospital accepts a current selected request; server verifies ownership, versions, destination revision and expiry; lock incident then resource rows in deterministic order, recheck server time after waits. All capacity writers follow the reviewed lock protocol. Allocate the entire bundle or none; one active hold and one pending request per incident. Expired holds do not reduce allocatable capacity; expiry correctness is independent of sweeper execution.
- Pending requests and alternate offers are not physical holds. Do not switch vehicle destination without crew authority. Safety diversion can proceed unconfirmed. Do not promise two holds; if optional atomic swap fails retain old valid hold. Handover consumes exactly once; capacity drops flag affected obligations at risk.
- Unknown suitability cannot be verified. Forecast readiness is not acknowledgement or capacity. No fake ETA or finite ETT for unresolved fallback. Preserve source observation time, age+ETA and deterministic ranking; use documented synthetic pathway rules.
- Authenticate server-side by role AND object on every read/write/delivery. Alternate offers see minimal metadata. Use allowlisted DTOs; no patient names, phones, Aadhaar, ABHA, actual records, secrets or clinical fields in logs/global events. No data exfiltration to AI providers. Pseudonymity is not anonymity.
- Persist event/outbox with state change, deliver only after commit; client recovers via authoritative snapshot and polling. Disconnected UI shows stale state and no verified live hold. Never blindly replay expired commands. No real public tile bulk caching.

## Autonomous execution addendum

Read [AUTONOMOUS_EXECUTION](docs/07-ai-context/AUTONOMOUS_EXECUTION.md), [AGENT_ORCHESTRATION](docs/07-ai-context/AGENT_ORCHESTRATION.md), [WORK_PACKAGES](docs/07-ai-context/WORK_PACKAGES.md), [AGENT_MEMORY](docs/07-ai-context/AGENT_MEMORY.md), [EXECUTION_STATE](docs/07-ai-context/EXECUTION_STATE.md), [QUALITY_GATES](docs/07-ai-context/QUALITY_GATES.md), and [MASTER_PROMPT](docs/07-ai-context/MASTER_PROMPT.md). These supersede task-by-task supervision and add early hosted preview delivery only; v4 domain and safety requirements, organizer permissions, dependencies and full P0 gates remain binding. Mandatory scoped branches, real PRs, meaningful incremental commits, CI and independent review; initial empty-repository bootstrap only exception.

## Working procedure

Inspect `git status --short --branch` and relevant history (if repository exists), actual files, test configuration, active task and dependencies. Preserve unrelated user changes. Execute dependency-ready work packages autonomously across multiple DEV tasks; record owner, FR/NFR/M/T IDs, allowed paths and acceptance criteria. If only asked to review, remain read-only. Do not scaffold unrelated features or perform destructive commands. Shared migrations, DTOs, event contracts and policy versions have a designated owner; coordinate changes before parallel edits. Use small changes with tests, never weaken checks just to pass a demo.

Commands in [ENVIRONMENT_SETUP.md](docs/03-development/ENVIRONMENT_SETUP.md) are proposed until scaffold and lockfiles exist. Check dedicated disposable test DB before migration or concurrency testing. Never reset persistent state, use `docker compose down -v`, force-push or delete user work without explicit authorization. Do not print secrets or run untrusted scripts. No external provider required for P0. Use [GIT_WORKFLOW.md](docs/03-development/GIT_WORKFLOW.md).

## Definition of done

Task accepted only when relevant tests actually run, evidence is recorded, changes reviewed and contract/migration impacts documented. Status vocabulary: NOT_STARTED, READY, IN_PROGRESS, BLOCKED, IN_REVIEW, DONE. No test results inferred from code inspection. P0 release requires T01–T09, forced T10, T11 snapshot/poll, T12–T14 (fixture routing for T13); T10 routine swap and T15 only if enabled. P1 starts only after DEV-028 / MS05 passes. No P2 feature work at the event. At hour 16 freeze features.

Every response/handoff includes task, changed files, commands and exact outcomes (including unrun), remaining blockers, known limitations, next task and review requirements. No claims of clinical benefit, production readiness or legal compliance. No real secrets/identifiers in handoff.

See [prompt library](docs/07-ai-context/PROMPT_LIBRARY.md). Revision 1.0: initial AI development instructions; no application implementation or test execution implied.
