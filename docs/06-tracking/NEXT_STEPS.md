# PranaRoute — Immediate continuation plan

**Version:** 1.2 | **Date:** 2026-12-08 | **Status:** Backend lifecycle and authorization repaired and green; next work is the frontend/backend integration, recovery and deployment.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md), [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md), [ACCEPTANCE_CRITERIA](../04-quality/ACCEPTANCE_CRITERIA.md). Synthetic demonstration only. Tracking conventions and new identifiers are proposed for team review.

## Autonomous launch (current)

Use [MASTER_PROMPT](../07-ai-context/MASTER_PROMPT.md) and [EXECUTION_STATE](../07-ai-context/EXECUTION_STATE.md) instead of the legacy single-task prompt below. DEV-001 authorization still applies; when accepted, execute dependency-ready packages continuously with Git PR gates and early public preview. Prior 47 documents plus seven new policy files = 54; no application work verified.

## 1. Current checkpoint

The backend now runs against real PostgreSQL 16 with 39 passing tests, CI is green on `main` after PR #1, and the request/hold/handover lifecycle plus the API object authorization were repaired on `fix/backend-correctness` (commits `ecad5b5`, `b4a9d76`, pushed for review). The remaining P0 gap is the integration layer: the frontend still runs on fixtures, the backend has no snapshot/poll recovery (T11), no alternate offers (T09), no fixture routing closure (T13), and there is no deployment URL. See [PROGRESS](PROGRESS.md) for canonical state and [ISSUES](ISSUES.md) for the open defect list (D-013 to D-017).

## 2. Next work packets, in order

| Order | Work | Acceptance / gate |
|---|---|---|
| 1 | Review and merge `fix/backend-correctness` | PR #2 green in CI, second pair of eyes on the capacity and authorization changes (D-017) |
| 2 | Frontend: separate fixture preview from backend-connected mode; remove the silent fallback on failed mutations (D-013) | No backend failure can look like a success; `npm run lint`, `tsc`, `vitest`, `build` green |
| 3 | Backend: incident snapshot endpoint and polling recovery, then WebSocket (DEV-026, D-014) | T11: disconnect, gap, resnapshot, reconnect without a false live hold |
| 4 | Backend: alternate offer on timeout/reject without a destination change (DEV-015/019, D-015) | T09: the crew destination revision never changes on its own |
| 5 | Backend: fixture routing with closure and unavailable results (DEV-010, D-015) | T13 |
| 6 | Backend: hold window uses the route ETA instead of the hard-coded 15 minutes (D-016) | Renew and release use the real ETA |
| 7 | Deployment: Vercel (web), Render (api), Supabase PostgreSQL, environment templates, health and readiness, CORS, WebSocket, smoke test, rollback note | A verified public URL, recorded in EXECUTION_STATE and PROGRESS |
| 8 | P0 acceptance run: T01–T09, forced T10, T11–T14 with evidence | DEV-028, MS05 gate |
| 9 | P1 increments only after MS05 passes | DEV-029–032, then DEV-033 freeze |

## 3. Review checklist for the open backend branch

- Confirm the capacity contract still holds: the confirmed free count is decremented only at handover, `allocatable = max(0, free - active unexpired hold units)` is derived at read time, and expiry correctness does not depend on a sweeper.
- Confirm the lock order is incident → request/hold → sorted capacity rows in every writer, and that no capacity writer locks an incident.
- Confirm a hospital can only accept, renew and release at its own facility, and a crew only its own incidents.
- Confirm the handover never fakes a consumption: CONSUMED, RECONCILED or UNRECONCILED, never a silent decrement.

## 4. Evidence checklist for the next sessions

| Evidence | Required input | State |
|---|---|---|
| DEC-001 / I-001 | Organizer rule or written clarification; permitted scope and timing | Pending |
| DEC-002 / I-002 | Named owners and backups for A–D; migration and contract owner | Pending |
| DEC-003 / I-003 | Actual OS, Git, Docker/Compose, Python, Node and npm versions; disk/memory availability | Recorded in the CI workflow; local versions logged per session |
| DEC-004 / I-004 | Synthetic-only ruleset and fixture review; no clinical protocol approval implied | Pending |
| DEC-005/006 | Auth and contract review owners; schedule freeze before dependent implementation | Lock order frozen in code; CSRF contract still open (I-005) |

## 5. Agent task prompt for the next packet

```text
Mode: BUILD. Read AGENTS.md, docs/01-planning/MASTER_PLAN.md,
docs/03-development/TASKS.md, docs/06-tracking/{PROGRESS,DECISUES,ISSUES,NEXT_STEPS}.md
and the open issue list in ISSUES.md.
Work only on the work packet named above. Keep the branch scoped, add tests that
fail without the change, run them against real PostgreSQL 16, and update the
tracking documents with the exact commands and outcomes.
Do not invent approvals, clinical protocols, test results or a deployment URL.
Never turn a failed backend mutation into a simulated success.
```

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 06 tracking baseline |
| 1.1 | 2026-12-07 | All batches integrated; resume at DEV-001 with evidence checklist |
| 1.2 | 2026-12-08 | Backend green and lifecycle repaired; resume with the frontend integration, recovery, fixture routing and deployment packets |
