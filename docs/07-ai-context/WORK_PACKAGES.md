# Autonomous work packages

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Autonomous execution policy; not implementation evidence.

Existing DEV IDs and dependencies remain canonical in ../03-development/TASKS.md. EP is an additional delivery checkpoint, not a new clinical requirement. Start independent lanes in parallel after their dependencies pass. Time allocation is a planning guide, not evidence or a guarantee.

| Package | Work | Exit evidence |
|---|---|---|
| WP00 | DEV-001 organizer/publication permission, owners, environment; bootstrap documentation and Git only if permitted | Evidence and owner matrix, verified remote, initial commit if authorized |
| WP01 | DEV-002–006: Compose, migrations, auth, fixtures, contract freeze | Fresh isolated DB migrate and seeded startup; CI and reviewed contracts |
| WP02 | DEV-007/008 in parallel with ready backend work DEV-009–014 | Role screens, capability/route/forecast/ETT tests and why-card |
| EP01 | First useful synthetic interactive prototype, deploy from approved branch or main after review; target before full P0 | Stable anonymous-access landing URL, real or explicitly fixture-only workflow, deployed smoke evidence |
| WP03 | DEV-015–020 coordination, capacity, expiry, fallback, persisted events | Real PostgreSQL contention, late acceptance and rollback tests; peer review |
| WP04 | DEV-021–027 integrate roles, pre-alert, arrival/handover, recovery, retention | Integrated user journey, authorization and recovery tests |
| WP05 | DEV-028 all mandatory P0 tests, public deployment upgrade from reviewed main | P0 gate and hosted smoke recorded; same submission URL |
| WP06 | DEV-029–032 only after P0; DEV-033 freeze/demo | Rehearsal, regression, verified release tag, backup |

EP01: initial responsive landing page, clear project description, demo banner, synthetic scenario selector and meaningful interaction (e.g. compare hospitals and view rationale from labeled fixtures). If a live backend slice exists, display it honestly; do not label mocked allocation as a confirmed real resource. Do not expose real dispatch, public admin reset, clinical intake for actual patients or shared writable secrets. If needed use static sandbox mode until an isolated authenticated hosted backend is safe. No placeholder-only landing page as a functional prototype. No P1 work before mandatory P0 passes.

Hosting preference: reuse an authorized project under the owner's account if present; otherwise consider Vercel frontend with a compatible backend and managed PostgreSQL when authorized. A static fixture preview may use GitHub Pages or an authorized static host. Verify actual provider availability, cost, CLI permissions, build configuration, HTTPS, and stable URL. Do not silently create paid resources. A full hosted backend must use scoped auth, restricted CORS/same-origin proxy, TLS, secrets management and isolated synthetic DB; no SQLite replacement for transactional capacity. Do not expose internal health details. If deployment blocked, deliver build artifact, exact missing steps and continue local P0. The code URL is not the prototype URL.
