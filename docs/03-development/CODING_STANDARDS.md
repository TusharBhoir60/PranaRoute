# PranaRoute — Coding and review standards

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed execution specification; not implementation evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md) (v4), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md). Batch 01–02 technical contracts control behavior. Execution IDs, branch names, task estimates and commands below are proposed team conventions. Synthetic demonstration only; check organizer pre-build permissions before implementation.

## 1. Architecture and code organization

FastAPI modular monolith; API parses/authenticates, services own use cases and transactions, repositories handle persistence, adapters encapsulate providers, schemas define allowlisted DTOs. No circular imports or ORM serialization in responses. Pydantic validates external input. Inject clocks and routing providers; pure forecast/ETT functions have no network/database side effects. Use SQLAlchemy explicit transactions and Alembic migrations. React/TypeScript feature modules consume typed API; TanStack Query handles snapshots, hooks handle view state. Keep optional integrations behind flags; default fixture mode must work offline from external providers.

## 2. Naming, types and quality

| Area | Proposed rule |
|---|---|
| Python | snake_case functions/modules; PascalCase types; explicit type hints on public interfaces; narrow exceptions |
| TypeScript | camelCase locals/functions, PascalCase components/types; strict mode; no `any` for API DTOs |
| API | `/api/v1`, snake_case JSON fields per API contract, consistent errors and UTC timestamps |
| DB | plural snake_case tables per schema; explicit FK/check/index names and migration revision |
| IDs / units | UUIDs internally; positive integer units, nonnegative finite durations; explicitly name seconds/minutes |
| Tests | Arrange/act/assert, deterministic fixture names, assert state and persisted counts rather than only HTTP success |

Proposed tools: Ruff lint/format, optional mypy, ESLint and Prettier; select/pin supported versions at MS01, do not assume already configured. Prefer small functions and clear invariants to needless abstractions. Comments describe why, not restating syntax. Never swallow DB errors or fake successful fallback. Avoid broad catches except boundaries with typed error mapping and sanitized logs.

## 3. Transaction review (mandatory)

- Every allocation, capacity update, release/renewal/consumption uses the database lock protocol. Incident first, then its request/hold, then sorted capacity rows. Do not lock another incident from a capacity-only writer. No HTTP/routing call inside transaction.
- Capture authoritative database time after blocking locks; check expiry/version again. Count only unexpired active allocations; one active hold, one pending request per incident; transition expired rows before unique-index reuse. No partial bundle, double decrement, expired revival or Redis authority.
- Store idempotency result with canonical request hash; same-key retry must not duplicate state or events. Changed body with same key conflicts. Persist business conflict transitions before returning 409. On uncertain commit, reconcile rather than issue new key blindly.
- Commit minimal event/outbox and audit alongside mutation. Publish after commit; dedup by scoped sequence. Snapshot and watermark consistent. Risk reflects current obligations, not stale cached flag.

## 4. Security, data and usability

Server object-level authorization for every command/read/subscription; no implicit trust in UI, URL IDs, actor supplied in request body or client clock. No real patients, identifiers, raw secrets, real dispatch, logs containing clinical data, or secret values in fixtures. Use explicit allowlists; offer recipients do not get full pre-alert. Session cookie/CSRF and origin policy per API doc; clear scoped cache on logout. No external AI services receive clinical payloads. Demo mode enforced on backend and shown on every screen. Never use payment as a gate. Never auto-diagnose, auto-switch destination, or gate care on a request. Unknown/estimated/held/at-risk/expired remain distinct; offline is not live. Map and routing provenance required.

## 5. Test and review minimum

Unit tests cover boundary values, stale/unknown reports and deterministic ties. API tests cover unauthorized roles, wrong facility/crew, invalid transitions, replay and error mapping. Transaction tests require real PostgreSQL with independent sessions; assert no partial allocations and events, test lock waits and failure. UI tests cover pending, conflict, stale, disconnect/recovery and no false confirmation. No test-only bypass in default demo runtime. Every PR lists FR/NFR/T, changed contract/DB paths, commands, evidence, failure cases and known gaps. New dependency/license and security-impact review required. Follow [GIT_WORKFLOW](GIT_WORKFLOW.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 03 execution plan; no code or test execution claimed |
