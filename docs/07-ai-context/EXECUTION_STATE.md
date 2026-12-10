# Execution state and resume checkpoint

**Version:** 1.8 | **Date:** 2026-12-10 | **Status:** Public self-service demo authentication, workspace isolation, and post-review safeguards verified on `feat/public-demo-auth` (PR #14; CI run `48489153808` 7/7 green at `3e6bd5c`), ready to push final safeguards commit and await remote CI & owner review.

**State:** IN_REVIEW (`feat/public-demo-auth`, [PR #14](https://github.com/TusharBhoir60/PranaRoute/pull/14)). Safeguards completed cleanly without disturbing P0/private behavior: PostgreSQL `pg_advisory_xact_lock` atomic active-workspace cap, right-to-left `TRUSTED_PROXY_CIDRS` IP resolution (no blind forwarded-header trust), configurable per-workspace incident cap & atomic multi-bucket mutation rate limits, `PUBLIC_DEMO_AUTH_ENABLED` defaulting `false` in `staging`/`production`, migration `downgrade()` refusal guard while public records exist, `app.cli.purge_public_workspaces`, and documented rollout/rollback sequence. Local verification on PostgreSQL 14 passed: Ruff (`70` files), `pytest` (`83/83`), Alembic check/downgrade/upgrade (`a4f9c2d1e8b3`) + repeated `seed` + purge `--check`, `deploy/check_config.py`, `docker compose config --quiet`, ESLint/`tsc`/`vitest` (`13/13`), Vercel build (`0` `demo123` in `dist/`), and Playwright (`24/24`).

| Field | Current value |
|---|---|
| Active package | WP05 (DEV-028 P0 acceptance & release-hardening gate) |
| Last verified CI | PR #14 run `48489153808` (`3e6bd5c`) — 7/7 jobs green (prior baseline PR #13 `48216903242`) |
| Active branch / base | `feat/public-demo-auth` / `main` (`258cc8ed`) |
| Latest local verification | Ruff clean (`70` files), `pytest` `83/83`, `vitest` `13/13`, `playwright` `24/24`, Alembic `a4f9c2d1e8b3` round-trip + purge `--check`, `check_config.py` + `docker compose config --quiet` exit 0 |
| Next authorized action | Commit safeguards, push `feat/public-demo-auth` to PR #14, verify remote GitHub Actions CI, and await owner approval before merge or Supabase migration + Render/Vercel rollout |
| Submission URL | NOT_DEPLOYED |
| Release mode | Full backend-connected mode with WebSocket + CSRF + snapshot recovery; hosted seed requires private `DEMO_USER_PASSWORD` / `DEMO_USER_PASSWORDS`; compiled frontend omits local password shortcuts |
| Critical blockers | Live hosted deployment awaits owner release execution/sign-off (not executed in PR stabilization) |


## DEV-028 browser stabilization checkpoint

- Scope and owner: PR #13, branch `test/p0-browser-validation`, owned by the project maintainer. Covers WP01 initialization, WP03 coordination, WP04 role UI/recovery, and WP05 P0 acceptance. Relevant contracts are FR-01–12, NFR-01–10, and modules M01–M14.
- Starting remote base `8c29db2415b52a0f38aa9adfe262431a5b670f47`, remote PR head `530e0530e460cd6635f0e32f9af47e2fe890d3b7`, local head `aecd2aeb12e7b13030b1d3fda3e9903761fd2528` plus pending local changes.
- Additional defects diagnosed and fixed during takeover stabilization:
  - `apps/web/src/api/useIncidentRecovery.ts`: `navigator.onLine` starts `false` on loopback-only/air-gapped hosts, causing initial WebSocket skip and perpetual stale/disconnected lockouts; also fixed same-millisecond timestamp `refreshAfter` comparison and socket close/recovery on snapshot error transitions.
  - `backend/app/core/config.py`: `allowed_origins` failed to parse JSON-array `ALLOWED_ORIGINS` strings (e.g. `["http://localhost:5173"]`).
  - `apps/web/index.html`: removed external Google Fonts network fetch causing offline console errors.
  - `apps/web/src/features/crew/CrewDashboard.tsx` & `RankModal.tsx` & `IncidentCoordination.tsx`: allowed transport/arrival without software gating, added door/success/failure ETT breakdown and granular timeline event formatting.
  - `apps/web/src/features/dispatch/DispatchDashboard.tsx` & `backend/app/api/v1/incidents.py`: added scoped `GET /api/v1/incidents/crews` (CREW/DISPATCH only), Dispatch draft creation, completed incidents list, coordination alerts (timeout/reject/conflict/at-risk/diversion), and schematic legend.
  - `apps/web/src/features/hospital/HospitalDashboard.tsx`: added UNRECONCILED review status and at-risk hold guidance; `backend/app/services/incident.py`: same-destination confirmation no longer bumps `destination_revision`.
  - `apps/web/tests/t14-acceptance.spec.ts`: fixed admin evidence regex colliding with `"vitals.updated"` event name and added T01/T03 ETT breakdown, T07 capacity drop at-risk, T08 hold renewal + UNRECONCILED handover, and T12 role route/Dispatch alert browser tests (22 total).
- Verification environment: sandboxed local PostgreSQL 14.25 (separate `pranaroute_test` for Pytest and freshly migrated + double-seeded `pranaroute` for Playwright), FastAPI/Uvicorn (`--workers 1`, Redis unset), and production `vite build` + `vite preview`. Also verified `vite build` with Vercel `build.env` (`VITE_DISABLE_WEBSOCKET=true`). Note: local PostgreSQL version in sandbox is 14.25 (Compose/CI target PostgreSQL 16).
- Post-CI release-hardening increment (`3b590402179e526c165531bc2cb290de2b5c23c`):
  - `backend/app/core/config.py` & `backend/app/cli/seed.py`: preserve `"demo123"` deterministically under `APP_ENV=demo` / `test`, while requiring private operator credentials (`DEMO_USER_PASSWORD` / `DEMO_USER_PASSWORDS`, minimum 12 chars, rejecting `"demo123"` and blank values) under `APP_ENV=staging` / `production`; safely remediate legacy `"demo123"` hashes in hosted mode, preserve existing custom credentials unless `--rotate-passwords` or `DEMO_USER_ROTATE_PASSWORDS=true` is passed, and fail atomically on role/facility/crew conflicts.
  - `apps/web/src/pages/LoginPage.tsx`: keep role-selection shortcuts out of production bundles (`vite build` + `vercel.json` produce zero `"demo123"` occurrences across `.js` and `.js.map`).
  - `backend/tests/test_seed.py` & `apps/web/src/__tests__/App.test.tsx`: added 13 backend PostgreSQL seed hardening tests (`72/72` Pytest passing) and 1 frontend login-hardening test (`10/10` Vitest passing), plus CLI `APP_ENV=staging` seed lifecycle verification and updated `docs/05-operations/DEPLOYMENT_GUIDE.md`, `deploy/.env.example.backend`, `deploy/DEPLOYMENT_CHECKLIST.md`, and `deploy/check_config.py`.
- Closure requires pushing to PR #13, green remote CI across all jobs (including `browser-acceptance` on PostgreSQL 16), and independent review before merging or cloud deployment. See [progress evidence](../06-tracking/PROGRESS.md#dev-028-stabilization-evidence).

At every coherent checkpoint update with timestamp, DEV/MS and work package IDs, actual branch and SHA, PR URLs, CI run/check results, executed commands + exit statuses, remaining issues, next dependency-ready task, and deployment URL/source SHA/verification details if available. Never include access tokens, cookies or passwords. Keep PROGRESS, HANDOFF, DECISIONS, ISSUES and SESSION_LOG consistent. Record a commit's SHA in a subsequent checkpoint or PR body, not as its own self-referential hash. On restart inspect actual Git state/PRs, compare to checkpoint, reconcile drift, resume without recreating finished work. Before context limits, save and push permitted changes and record any incomplete work honestly.