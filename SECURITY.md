# PranaRoute — Security, privacy and responsible reporting

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed quality specification; no implementation or test execution claimed.

**Scope:** isolated synthetic-data hackathon demo only. [Master plan](docs/01-planning/MASTER_PLAN.md), [constraints](docs/01-planning/CONSTRAINTS.md), [API specification](docs/02-design/API_SPECIFICATIONS.md), [database specification](docs/02-design/DATABASE_SCHEMA.md) control domain semantics. No production security or legal compliance certification. Proposed controls require review and execution evidence.

## 1. Data and trust boundaries

Do not collect or process real patient names, phone numbers, Aadhaar, ABHA, actual records, actual dispatches or real hospital capacity. Synthetic identifiers and optional minimum invented vitals only. Treat pseudonymous IDs, locations, timestamps and clinical fields as potentially linkable even in design. No external AI service receives clinical payloads or credentials. Frontend, providers, caches and notifications are untrusted; FastAPI authorization and PostgreSQL transactions are authoritative. Redis is optional transport/cache and cannot allocate. Every screen identifies demo mode.

| Boundary | Required control |
|---|---|
| Browser → HTTP API | Authenticated session, CSRF checks on mutations, strict DTO allowlist, bounded input, version/idempotency checks |
| Browser → WebSocket | Valid session, Origin checks, incident scope, reauthorization on access changes; notification only |
| API → PostgreSQL | Restricted DB role, parameterized queries, transaction guards, dedicated isolated test DB |
| Hospital/readiness provider → API | Authenticated facility scope, event ID/version, observation time and conflict validation; synthetic adapter first |
| API → events/outbox | Minimal typed payload; no clinical fields in general audit/events; committed invalidations only |
| Browser storage/logs/evidence | Minimal permitted data, stale timestamps, cache purge/logout isolation, no tokens or real identifiers in logs |

## 2. Access control matrix

C = assigned crew, D = authorized dispatcher, H = facility-scoped hospital staff, A = isolated demo admin. Scope check on every object; roles alone insufficient. Exact route permissions follow API specification; dispatch assist does not grant independent destination mutation without approved crew authorization policy.

| Operation | C | D | H | A |
|---|---|---|---|---|
| Create/read incident | Assigned | Authorized | Read permitted incoming scope only | No automatic clinical access |
| Confirm intake, en-route, destination/diversion, vitals | Assigned | Assist only per approved policy | Deny | Deny |
| Rank and create request | Assigned | Authorized | Deny | Deny |
| Read requests / receiving pre-alert | Assigned | Authorized minimized view | Own facility; clinical minimum only for authorized selected receiving team; alternate metadata minimal | Deny by default |
| Report readiness / accept/reject | Deny | Deny | Own facility/request | Deny |
| Renew hold | Deny | Deny | Own facility/hold | Deny |
| Release hold | Assigned scoped | Approved assist only | Own facility/hold | Deny |
| Arrival / handover | Arrive only | Assist only | Receiving handover only | Deny |
| Full incident event history/WS | Assigned | Authorized | Deny; scoped polling instead | Deny by default |
| Reset fixtures / simulator | Deny | Deny | Deny | Explicit isolated-demo confirmation |

Verify permissions against actual frozen contract, including cancellation and facility list endpoints. Alternate hospital offer is not authority for full clinical pre-alert; remove access when scope changes. Use distinct seed accounts and no universal shared hospital credential.

## 3. Authentication, transport and secrets

Proposed Batch 02 session design: signed short-lived server session in HttpOnly SameSite cookie, Secure in TLS deployment, same-origin UI/API with reverse or dev proxy, CSRF token on writes, WS Origin verification. Team confirms exact session expiry/revocation design. Hash passwords using reviewed password-hashing library; no plaintext passwords in tracked source. Login and write endpoints rate limited by appropriate actor/source; exact thresholds configurable and reviewed. Logout invalidates session per approved design and clears client caches; reject expired/revoked access and replays from unauthorized actors. No wildcard credentialed CORS, no clinical details in query strings, no session tokens in localStorage/logs. Local HTTP only isolated development; if deployed require TLS, secure settings and review. `.env` ignored; `.env.example` placeholders; server secrets never in VITE_ variables or AI prompts. Use pinned supported dependencies and review dependency warnings; do not claim scans were run until evidence exists.

## 4. Mutation and resource integrity

Authenticate and authorize before idempotency replay; check request hash and scoped key, revisions, role and ownership. Recheck server expiry after blocking locks, use single PostgreSQL transaction and deterministic lock order for all capacity writers. One active hold and one pending request per incident; no partial allocation. Database failure is unconfirmed; cache or client cannot grant. Events emitted after commit only. Never trust client-provided expiry, capacity, role or success flag. Late/foreign/superseded commands cannot allocate; valid duplicate returns stored outcome and fetch current snapshot separately. Admin cannot force-accept or bypass accounting. No automatic destination switch or software requirement before necessary transport.

## 5. Privacy, retention and logs

Allowlist role-specific responses; do not serialize ORM objects. Deny unrecognized mutation fields; keep generic notification previews. Audit actor/action/target/time/reason/policy only where necessary, no raw clinical fields, cookies or secrets. Minimize event payloads and idempotency result records; sanitize exception traces and SQL logs. Cache only essential permitted data, avoid storing clinical payload offline unless explicitly required and reviewed, clear scoped caches on logout/assignment change/purge. Synthetic retention exercise: purge clinical payload 24h after handover/cancel, inspect rank snapshots, event/audit, logs, idempotency and browser caches for residual clinical data. Abandonment, backup deletion and actual legal retention remain open; no anonymity or DPDP compliance claim. Family tracking P2 only; opaque cryptographic token >=128 bits, stored hashed, scoped read-only, expiry/revocation/rate limiting, no clinical data; requires separate review.

## 6. Security verification cases

| ID | Negative case | Pass condition |
|---|---|---|
| SEC-01 | Missing/expired session; wrong role | Denied without protected data or mutation |
| SEC-02 | H-A reads/accepts H-B request; C-A reads C-B incident | Denied without data leakage or changes |
| SEC-03 | Foreign hold renew/release; stale revision or late accept | Denied, no new grant or expiry revival |
| SEC-04 | Repeat idempotency key after access revoked; different payload | Authorization rechecked; reject unauthorized/mismatch, no duplicate state |
| SEC-05 | Missing/invalid CSRF or foreign WS Origin | Reject; no unauthorized stream or state change |
| SEC-06 | Alternate offer and superseded receiving team | Only authorized minimal data; no obsolete clinical access |
| SEC-07 | Unrecognized direct identifier fields, malformed inputs | Validation rejects; no sensitive payload persisted/logged |
| SEC-08 | Logout/reconnect/assignment change | Session and cache controls verified; no unauthorized stale access |
| SEC-09 | Log, event, audit, response and evidence inspection | No secrets or disallowed clinical fields; role-specific allowlists |
| SEC-10 | Synthetic purge exercise and admin reset guard | Purge tested; non-demo reset refused; unresolved backups explicitly noted |
| SEC-11 | DB outage, transaction rollback and Redis failure if enabled | No fake confirmation; polling when applicable; no secondary authority |
| SEC-12 | Deployment/config review | No committed secrets; rate limiting and TLS/secure settings checked if deployed |

SEC IDs are proposed subchecks for T12 and relevant T04–08/T11/T14/NFR-03/08/09, not replacements. Record exact execution or NOT_RUN. Any data exposure, unauthorized mutation, fake hold or transaction bypass blocks affected demo functionality. See [testing strategy](docs/04-quality/TESTING_STRATEGY.md) and [risk register](docs/04-quality/RISK_REGISTER.md).

## 7. Responsible reporting and containment

No public security contact or supported production versions have been established. Report privately to the project owner/designated security reviewer through a team-approved channel; do not post secrets or sensitive evidence in public issues. Include affected commit, synthetic reproduction, expected/actual behavior and impact, with tokens/identifiers redacted. If suspected real data or secret exposure occurs, stop affected service/sharing, notify owner, restrict access, rotate affected credentials, preserve minimal protected evidence, assess affected scope and follow applicable reviewed obligations. Do not claim containment or deletion before verification. Review corrective change and rerun relevant acceptance tests before reopening access.

No real pilot until clinician/operational approvals, privacy and regulatory review, integration agreements, security assessment and retention obligations are addressed. This document does not itself establish compliance.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 05 quality documentation; review before use |
