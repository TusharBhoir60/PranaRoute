# PranaRoute — Portable project context for AI agents

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Documentation baseline; implementation unverified.

Read [AGENTS.md](../../AGENTS.md) before using this context. This is a navigation aid, not a replacement for detailed contracts. Controlling source: [MASTER_PLAN.md](../01-planning/MASTER_PLAN.md) (v4); the original pitch is historical where superseded.

## 1. Product and objective

Intelligent Emergency Routing, Reliability-Aware Hospital Selection & Hospital-Confirmed Resource Coordination. Tagline: Not the nearest hospital. The right hospital, sooner. The original Mumbai concept addresses mismatch between nearest and ready facilities, stale readiness, simultaneous demand and lack of advance notification. Demonstrate a safer logistics decision workflow using synthetic inputs, not measured clinical improvements. Intended users: assigned crew, dispatcher, hospital staff and demo admin. Family view later. The system neither diagnoses nor prescribes; one invented suspected-STEMI logistics pathway is clinician-entered and versioned, not a validated clinical protocol. No real emergency use or patient records.

## 2. Binding design at a glance

| Area | Baseline |
|---|---|
| Backend | FastAPI modular monolith, Pydantic, SQLAlchemy, Alembic |
| Frontend | React 18 + TypeScript + Vite + Tailwind; TanStack Query; role-specific UI |
| Authority | PostgreSQL; PostGIS only if needed; Redis optional cache/pub-sub |
| Routing | Deterministic fixture provider first; GraphHopper P1, local/authorized MapLibre assets or schematic |
| Events | Persist incident sequence/outbox in transaction; HTTP snapshots + scoped notification; polling fallback |
| Identity | Seeded individual demo users CREW/DISPATCH/HOSPITAL/ADMIN with object checks |
| Offline | Essential stale/reconnect behavior P0; cache app shell/authorized geometry P1; no offline live hold |
| Testing/deploy | Local Docker Compose; Pytest and real PostgreSQL; Vitest/Playwright where feasible |

Dependency pins and some proposed interface details await team review. See [TECH_STACK](../02-design/TECH_STACK.md) and [SYSTEM_ARCHITECTURE](../02-design/SYSTEM_ARCHITECTURE.md).

## 3. Canonical workflow

Dispatch creates draft → assigned crew confirms clinician-entered pathway, acuity, origin → eligibility + readiness forecast + route/ETT snapshot → crew selects destination → authenticated 60s hospital request while transport proceeds → accept selected destination and atomic bundle allocation OR reject/timeout/conflict → offer alternate without automatic switch → crew confirms or diverts unconfirmed → arrival → authorized hospital handover and resource accounting → retention exercise. No waiting for a reservation to start care/travel. Alternate acceptance is an offer, not a hold. Pre-alert is restricted to current authorized receiving staff.

State vocabulary (guards in [DATABASE_SCHEMA](../02-design/DATABASE_SCHEMA.md)):

| Aggregate | Values |
|---|---|
| Incident | CREATED, EN_ROUTE, ARRIVED, HANDED_OVER, CANCELLED |
| Request | PENDING, ACCEPTED_HELD, ACCEPTED_OFFER, REJECTED, TIMED_OUT, CANCELLED, CAPACITY_CONFLICT |
| Hold | ACTIVE, CONSUMED, RELEASED, EXPIRED, REVOKED; AT_RISK flag |
| Destination | crew-confirmed facility + revision + confirmation status distinct from hold validity |

## 4. Algorithm and capacity reference

Only known suitable definitive-care facilities qualify; show exclusions/manual stabilization path when none. Do not infer a clinical diagnosis. Missing or conflicting reports are labeled, not made falsely fresh. Arrival forecast: `p0_eff = r*p0 + (1-r)*pi`; `p_arrival = pi + (p0_eff-pi)*exp(-lambda*(age+ETA))`. Clamp probability inputs, reject invalid time, retain source and model version. `T_success = travel + ready_door`; `T_failure = travel + detection_retriage + transfer_to_backup + backup_door`; `ETT = p*T_success + (1-p)*T_failure`. Backup readiness assumed in demo; unresolved backup gives no invented finite score. Tie by ETT, travel, facility ID. Quality labels, forecast and acknowledgement remain separate. Reliability learning optional and deduplicated against actual verified synthetic observations, not silence or honest decline.

Capacity free count is physical unoccupied staffed units, including earmarked units; `allocatable = max(0, free_count - active_unconsumed_hold_units)`. Pending requests not held. Only transactional acceptance grants a bundle. A confirmed hold is scoped, time-limited, can become at risk. Handover decrements count and consumes hold in same transaction. No partial allocations or duplicate consumption. For detailed rules see [ALGORITHM_DESIGN](../02-design/ALGORITHM_DESIGN.md), [DATABASE_SCHEMA](../02-design/DATABASE_SCHEMA.md) and [DATA_FLOW](../02-design/DATA_FLOW.md).

## 5. Scope and source map

| Need | Document |
|---|---|
| Product constraints and feature priority | [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md) |
| Acceptance IDs FR-01–15, NFR-01–10, T01–15 | [REQUIREMENTS](../01-planning/REQUIREMENTS.md) |
| Module IDs M01–16 and owner slots | [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md) |
| DTOs, roles, errors, event names | [API_SPECIFICATIONS](../02-design/API_SPECIFICATIONS.md) |
| Screen states and interactions | [UI_UX_SPECIFICATIONS](../02-design/UI_UX_SPECIFICATIONS.md) |
| Eight synthetic facilities, scenarios, comparator design | [DATA_AND_SIMULATION](../02-design/DATA_AND_SIMULATION.md) |
| DEV-001–033, MS00–07 | [TASKS](../03-development/TASKS.md), [ROADMAP](../03-development/ROADMAP.md) |
| File paths, setup, branching | [FOLDER_STRUCTURE](../03-development/FOLDER_STRUCTURE.md), [ENVIRONMENT_SETUP](../03-development/ENVIRONMENT_SETUP.md), [GIT_WORKFLOW](../03-development/GIT_WORKFLOW.md) |

P0: fixture routing, capability/forecast/ETT, requests/holds, forced diversion, three operational screens, scoped pre-alert, events/recovery and handover. P1: validated GraphHopper closure, offline cache, simulator/reliability, routine atomic swap; only after gate. P2: family tracker, multilingual, real feeds, clinical pathways, actual deployments. 18-hour milestone plan is an estimate, not elapsed work.

## 6. Current knowledge and open decisions

Batches 01–03 specify the project; Batch 04 establishes agent workflow. No source implementation, git revision, running service or passing tests evidenced by these documents. Initial next candidate DEV-001 / MS00 (confirm organizer pre-build rules, assign owners, review policies, local versions, contract freeze). Further review includes authentication/session design, hold maximum and offer expiry, capacity-loss and unconfirmed-handover reconciliation, map rights, backup/retention policy and optional simulation parameters. Do not invent approvals or import unrelated project data. Use [HANDOFF](HANDOFF.md) for the next session.

Revision 1.0: portable context derived from v4 and Batches 01–03.
