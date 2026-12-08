# PranaRoute — Current handoff and session transfer protocol

**Version:** 1.4 | **Date:** 2026-12-08 | **Status:** All seven feature branches merged; full backend + frontend integration complete; deployment preparation next.

## 1. Current state

The repository is live and the backend runs against real PostgreSQL 16. `main` is at `c5b310a` (all seven PRs merged, CI green, 43 backend tests). Backend fully implemented with all P0 features. Frontend fully integrated with real backend API and WebSocket. Prototype URL NOT_DEPLOYED.

| Field | Current value |
|---|---|
| Active milestone | MS05 — P0 acceptance gate in progress |
| Next candidate | Run full P0 acceptance suite (T01–T14), then deployment config |
| Mode | BUILD |
| Branch / commit | main / main / c5b310a |
| Owner | Single developer so far; owner slots A–D still unassigned (I-002) |
| Runtime/test evidence | `pytest tests/ -q` → 43 passed against PostgreSQL 16; CI run 47971765782 green |
| P0 gate | T01–T13 have backend evidence; T14 browser journey in progress |
| P1/P2 | Not started |

## 2. Carry-forward decisions and blockers

Preserve PostgreSQL transactional bundles, clinician authority, synthetic-only data, role/object checks, explicit staleness, fixture routing first and event snapshot recovery. v4 supersedes original Redis bed allocator. Do not regress to universal ICU requirement or automatic triage. Proposed detailed contracts remain reviewable: dependency pins, auth/session/CSRF mechanism, maximum hold lifetime, alternate offer TTL, capacity reconciliation, unconfirmed handover, event replay/retention and mapping licenses. Organizer permissions, team ownership and hardware/toolchain unknown. No external credentials required P0. Clinical, legal and real integration validation out of scope and unresolved. See [MASTER_PLAN](../01-planning/MASTER_PLAN.md) §15 and [CONSTRAINTS](../01-planning/CONSTRAINTS.md).

New in this session: capacity contract implemented as documented (confirmed free count decremented only at handover), lock order frozen as incident → request/hold → capacity rows, password hashing uses `bcrypt` directly. Fixture preview mode explicitly separated from backend-connected mode (no silent fallback). Snapshot recovery endpoint implemented. Alternate offers created on timeout/reject. Fixture routing with closure scenarios returns NO_ROUTE exclusion. Hold window uses route ETA from rank snapshot. WebSocket notifications with token auth. Transactional outbox delivery with exponential backoff.

## 3. Resume procedure for next agent

- Read [AGENTS](../../AGENTS.md), this handoff and [PROJECT_CONTEXT](PROJECT_CONTEXT.md). Locate current tracking documents if present. Inspect actual git status and branch if repo exists; preserve user changes. Do not assume directories in planned tree exist.
- Compare claimed progress with actual code and test evidence. If different, report mismatch and update only with verified evidence. Select next unblocked task from DEV-001–033. Read its FR/NFR/M/T mappings and relevant contracts.
- State mode, owner, scope and intended outputs. Do not start code before permission or silently decide unresolved safety/contract semantics. Use [PROMPT_LIBRARY](PROMPT_LIBRARY.md) for a bounded task packet.
- End with complete handoff below. When formal tracking files are created, keep one canonical progress record and link this handoff to it; avoid duplicated inconsistent statuses.

## 4. Copyable handoff template

```text
Session date/time (UTC):
Agent / human owner / mode:
Task ID / milestone / module / FR / NFR / T IDs:
Organizer authorization reference (if BUILD):
Repository branch and initial HEAD / final HEAD:
Initial status and preserved user edits:
Task status (NOT_STARTED/READY/IN_PROGRESS/BLOCKED/IN_REVIEW/DONE):
Goal and acceptance assertions:
Changed paths with purpose:
Shared contract or migration changes / approval evidence:
Commands actually run, working dir, tool versions, exit codes:
Test matrix: passed / failed / not run; exact output/evidence paths:
Security, concurrency, privacy and synthetic-provenance checks:
Known defects, assumptions, open decisions, severity:
Rollback instructions (non-destructive first):
Next eligible task / dependency status / owner:
Required human review:
```

Include concise reproduction steps and sanitized snippets, not secrets, session tokens or actual clinical data. Separate mock/UI evidence from real DB evidence. Do not omit first-run failures just because rerun passes; note uncertainty. Link precise changed paths and revisions rather than copying all source. Do not mark DONE merely for passing one test; require review and relevant acceptance. On blocked task record reason and smallest safe next step; never promise asynchronous work.

## 5. Example (illustrative, not executed)

DEV-017 / MS03 / M07 / FR-06 / T04–07. Status BLOCKED until DEV-016 reviewed and committed; actual branch unknown; no commands run, tests NOT_RUN. Next action: verify dependency and freeze capacity-writer lock protocol with owner A, then implement atomic acceptance and real PostgreSQL race tests. No claim of working allocation.

Revision 1.0: first handoff at documentation stage; future sessions replace current-state section only with evidence and retain prior history in tracking.

Revision 1.1: integrated all seven documentation batches and refreshed the resume pointer; no application evidence.

Revision 1.2: replaced the current-state section with the verified application state, the CI and test evidence, and the open defect list (D-001 to D-017).

Revision 1.3: five feature branches complete with 43 backend tests; D-013, D-014, D-015, D-016, T09, T11, T13 addressed; CI pending on branches.

Revision 1.4: all seven feature branches merged; full stack integrated; CI green on main; P0 acceptance gate next.


## Current autonomous handoff

Use [MASTER_PROMPT](MASTER_PROMPT.md) and [EXECUTION_STATE](EXECUTION_STATE.md). Earlier single-task review instructions are superseded by continuous dependency-ready execution once DEV-001 authorization is accepted. Public prototype URL checkpoint is added; no URL verified.