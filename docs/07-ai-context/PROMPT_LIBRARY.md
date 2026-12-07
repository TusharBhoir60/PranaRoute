# PranaRoute — Reusable AI task prompts

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed templates for approved agents; no execution implied.

Use with [AGENTS](../../AGENTS.md), [AI_INSTRUCTIONS](AI_INSTRUCTIONS.md), [IMPLEMENTATION_RULES](IMPLEMENTATION_RULES.md) and [TASKS](../03-development/TASKS.md). Substitute placeholders with verified facts. Model roles are suggestions, not required availability. Prompts do not authorize pre-build, external sharing, clinical use or destructive operations. Read repository files locally where possible; never paste secrets or actual patient data into provider prompts. Each prompt is a task packet; include common envelope, chosen specialization and actual acceptance assertions.

## 1. Common envelope (prepend to any task)

```text
Project: PranaRoute; synthetic emergency logistics demo, not clinical deployment.
Mode: [PLAN / BUILD / REVIEW / VERIFY / HANDOFF]. Task: [DEV-ID]; milestone [MS]; owner [slot/person].
Read root AGENTS.md, docs/07-ai-context/PROJECT_CONTEXT.md, docs/01-planning/MASTER_PLAN.md,
REQUIREMENTS.md and CONSTRAINTS.md, relevant docs/02-design contracts, docs/03-development/TASKS.md.
Inspect actual repository state and preserve unrelated work. Confirm dependencies and event authorization.
Allowed paths: [paths]; non-goals: [scope exclusions]. FR/NFR/M/T IDs: [IDs].
Acceptance assertions: [explicit measurable checks]. Shared contract changes require owner review.
If missing evidence or conflict, report exact source, impact and blocker; do not invent decisions.
Use synthetic data only, PostgreSQL authority, crew choice, no unconfirmed-as-held state.
Return changed paths, commands and exact outcomes, tests passed/failed/unrun, limitations, review needs,
and next task using HANDOFF.md. Do not claim success without evidence.
```

## 2. P-01 — Planner / first session (DEV-001, MS00)

```text
PLAN, read-only. Review v4 and Batches 01–04, particularly DATABASE_SCHEMA, API_SPECIFICATIONS,
ALGORITHM_DESIGN and REQUIREMENTS. Produce a consistency review with decisions requiring approval:
organizer permissions, owner slots, dependency pins, migration ordering, authorization/session model,
request/offer/hold timing, accounting semantics, event/snapshot contract and synthetic fixtures.
Map each conflict to source paths, DEV/FR/T IDs, risk, safe interim behavior and decision owner.
Verify P0/P1 split. Do not create source code or declare team approval. End with recommended first unblocked task.
```

## 3. P-02 — Scaffold and schema (DEV-002/003/004, one at a time)

```text
After DEV-001 authorization and reviewed contracts, implement only [DEV-002 or DEV-003 or DEV-004].
Use proposed repo layout and pinned versions agreed by owner. DEV-002: local Compose/config/health;
DEV-003: Alembic schema, checks/FKs/unique active indexes and shared transaction helper;
DEV-004: scoped demo login/session and object permission tests. No live credentials, no external services.
Run appropriate clean startup or migration against explicitly disposable DB. Include rollback and exact commands.
Do not add unapproved auth scheme or weaken checks. Stop if database target not demonstrably disposable.
```

## 4. P-03 — Fixtures, suitability, readiness and ETT (DEV-005, 010–014)

```text
Select a single ready task. Follow DATA_AND_SIMULATION, ALGORITHM_DESIGN and frozen DTOs.
Use eight invented facility profiles, deterministic route cases and explicit simulated provenance.
Validate observation versus receipt timestamp and source versions. Unknown capability never verified.
Forecast uses age+ETA, prior convergence; ETT uses separate success/failure branches, no double-counting.
No backup → unresolved risk, no fabricated ETA; deterministic ties. Implement pure functions and golden tests
for the documented example, break-even, stale/open/full, missing/conflict and route unavailable as relevant.
No clinical inference; no capacity writes in forecast. Report T01–03/T13 evidence relevant to task.
```

## 5. P-04 — Coordination service and concurrency (DEV-015–019)

```text
Build only selected task with dependencies merged. Read DATABASE_SCHEMA transaction/lock protocol,
API_SPECIFICATIONS and DATA_FLOW. Request 60s server expiry, distinct offer/hold, idempotency and revisions.
All capacity writers use shared deterministic lock order. Recheck expiry after lock waits; allocate full bundle
or none, one active hold; capacity loss flags at-risk. Persist event/outbox with state change, commit before publish.
Test T04 twenty concurrent real PostgreSQL contenders for one bundle (one winner); T05 capacity two and missing unit;
T06 same-key retry, mismatch, stale revision, late accept; T07 capacity update race; T08 expiry and consume once;
T09 timeout/reject no destination switch; T10 forced diversion unconfirmed. Run only relevant tests, report rest unrun.
Do not use SQLite as race evidence or Redis as authority; never add a second active hold. Routine swap P1 only.
```

## 6. P-05 — Web mock / integration (DEV-007/008, 022–024)

```text
Build one authorized role screen task against approved API and UI_UX_SPECIFICATIONS.
Mock mode visibly mock; integration uses scoped server DTOs, never raw database objects.
Crew sees capability/explanation, source age, request/offer/hold separately, manual and override paths;
dispatch assists without changing destination; hospital sees own current requests, countdown and accept/reject.
No optimistic confirmed hold, no automatic destination change, no UI-only security. Handle 401/403/404/409/422/503,
stale data and reconnect; keep controls accessible and no driver interaction while driving.
Use TypeScript contract parity and component tests; run actual build. Report T01/T06/T09/T12/T14 as applicable.
```

## 7. P-06 — Events, privacy, handover (DEV-020/021/025–027)

```text
Select one ready integration task. Follow role allowlists and persisted per-incident sequence contract.
Transactionally append minimal events and outbox; scoped invalidation, duplicate/gap handling and consistent snapshot.
Hospital sees current selected receiving pre-alert only, alternates minimal; revoke scope on reassignment/logout.
Arrival != treatment readiness. Handover authorized, exactly-once consumption and explicit reconciliation when needed.
Test cross-facility/crew access, WS subscription scope, cache clear, disconnect/reconnect, snapshot/poll fallback,
retention exercise and sanitized logs. No actual identifiers or raw clinical values in general events/audit.
Report applicable T08/T11/T12/T14 and unresolved retention/backup policy.
```

## 8. P-07 — Independent safety/security review (read-only)

```text
REVIEW. Inspect actual diff from [base] to [head], contracts and tests, not just builder summary.
Prioritize lock order, partial/duplicate allocation, expiry after waits, idempotency replay authorization,
capacity race, handover consumption, stale-state UI, wrong-facility access, scope changes, and privacy leaks.
For each finding: severity, exact path/line, reproduction/interleaving, expected vs observed, FR/T ID,
minimum fix and regression test. Distinguish confirmed issue vs hypothesis and evidence limitations.
No edits unless separately authorized. Do not approve release based on mock or unit tests alone.
```

## 9. P-08 — Debug a blocker

```text
Given [failing command, sanitized output, revision, environment], reproduce narrowly in a disposable environment.
Check contract/version drift, configuration, race timing or role scope before proposing patch. State hypotheses and
observations separately. Preserve unrelated edits and avoid broad refactors, dependency churn or suppressed tests.
If BUILD authorized, make smallest fix and add regression test; rerun original and impacted tests.
Return exact commands/exit codes, cause confidence and unresolved failures; no fabricated logs.
```

## 10. P-09 — P0 gate and demo freeze (DEV-028/033)

```text
VERIFY. Confirm authorized local isolated environment and commit. Run actual T01–09, forced T10,
T11 snapshot/poll, T12, T13 fixture, T14; if P1 enabled also applicable routine swap/GraphHopper/T15.
Rehearse two crews competing for one bundle, one conflict/fallback, crew-confirmed diversion, arrival/handover,
and scoped event recovery. Record evidence and exact test outcomes; no clinical benefit claims.
Any failed/unrun required test blocks P0 pass. Cut P1, not safeguards. At hour 16 freeze features.
Capture sanitized demo evidence, startup steps and limitations; recorded run never represented as live.
```

## 11. P-10 — Optional enhancement (DEV-029–032)

```text
Only after verified DEV-028/MS05 pass and owner approval. Select one optional feature, not all.
GraphHopper: authorized clipped map, real closure/no route behavior; offline: stale status and permitted geometry;
simulation: independent truth and policy occupancy, reproducible seeds and explicit failed cases;
routine swap: all-or-none allocate new/release old with rollback retaining valid old hold.
Run relevant T10/T11/T13/T15 plus P0 regression. Disable optional feature if destabilizing core.
Never add P2/live integration or claim clinical validation.
```

## 12. P-11 — Session handoff

```text
HANDOFF. Read current HANDOFF.md and task backlog; inspect actual changed files and command evidence.
Record task status, branch/commit, requirement/test mapping, paths, approvals, exact tests passed/failed/unrun,
known limitations, rollback and next eligible task. No secrets or clinical payloads. Do not fabricate progress.
If formal tracking files exist, update canonical records only where supported and keep references consistent.
```

Revision 1.0: eleven reusable prompt specializations plus common envelope. Templates are not evidence of execution.
