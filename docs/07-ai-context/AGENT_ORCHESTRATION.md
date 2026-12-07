# Agent orchestration

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Autonomous execution policy; not implementation evidence.

Lead agent owns dependency graph, scope, integration and release evidence. Use capable available models; do not block on the exact model names in the historical plan. If subagent tools are unavailable, perform roles sequentially and seek a genuine independent review for critical changes.

| Lane | Ownership | Boundary |
|---|---|---|
| Lead/integrator | Task graph, shared contract freeze, review queue, release | Sole coordinator of shared migrations, DTOs and event changes |
| Backend | FastAPI, PostgreSQL, auth, requests, allocation, events | One writer for migrations; all capacity writers follow the lock protocol |
| Intelligence | Synthetic fixtures, eligibility, forecasts, ETT, routes | No unreviewed clinical rules; deterministic tests |
| Frontend | Crew/dispatch/ER, accessible UI, fixture and API adapters | No direct DB access, secrets, or UI-only authorization |
| Reviewer/release | CI, independent safety/concurrency review, hosted smoke | No self-approval or bypass of branch rules |

One branch/worktree per independent work packet. Declare touched paths and contracts before delegation. Freeze shared schema before parallel UI work; use versioned DTO mocks. No simultaneous edits to the same shared files. Use current main or explicit dependency branch and record base SHA; never merge dependent PRs out of order. The integrator serializes changes to central tracking files and reconciles results. Agent identities must reflect actual authors; no synthetic collaborator activity or artificial history.

If reviewers or hosted credentials are unavailable, prepare draft PRs or deploy-ready configuration and record blockers; continue independent work. Use real team accounts only as authorized. Do not share secrets or real patient data with model providers.
