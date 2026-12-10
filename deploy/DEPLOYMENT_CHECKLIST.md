# PranaRoute release checklist

Use the [deployment guide](../docs/05-operations/DEPLOYMENT_GUIDE.md) for commands and environment settings.

## Local acceptance

- [ ] CI is green at the release candidate SHA, including configuration checks and full-stack Playwright.
- [ ] Mandatory P0 tests passed on the local synthetic stack and a reviewer approved the release.
- [ ] Fresh PostgreSQL migration and repeatable seed were verified without Redis.
- [ ] The owner approved manual deployment to the prepared projects.

## Approved hosting rollout

- [ ] Supabase target verified as the dedicated Mumbai synthetic project, with Data API disabled and TLS Session pooler on port 5432.
- [ ] Operator applied and verified Alembic using the separate synchronous pooler URL and seeded the designated demo database using private `DEMO_USER_PASSWORD` / `DEMO_USER_PASSWORDS` (not the local default password).
- [ ] Render Free service uses Singapore, Python 3.12, repository root, one worker, `/health`, and fixture routing.
- [ ] Render environment contains the runtime database URL, a generated signing key, and the exact allowed Vercel HTTPS origin.
- [ ] Vercel uses `apps/web`, Vite, `npm ci`, `npm run build`, and `dist`. `PRANAROUTE_RENDER_ORIGIN` uses the verified Render HTTPS origin.
- [ ] Auto-deploys disabled. Owner manually deployed the reviewed revision and recorded both URLs and SHAs.

## Hosted smoke

- [ ] Open a role dashboard deep link. Verify demo labeling, authenticated data, session rehydration, and sign-out.
- [ ] Confirm `PUBLIC_DEMO_AUTH_ENABLED=false` during migration (`a4f9c2d1e8b3`), verify private login/health, then enable `PUBLIC_DEMO_AUTH_ENABLED=true` deliberately with `TRUST_PROXY_HEADERS=true` and `TRUSTED_PROXY_CIDRS` configured.
- [ ] Verify public demo entry creates an isolated workspace for Crew/Hospital/Dispatcher, supports shared-code coordination, isolates unrelated workspaces, and blocks `/admin` and `/simulation/*`.
- [ ] Record failsafe rollback note: before downgrading schema or rolling back to a pre-workspace revision, set `PUBLIC_DEMO_AUTH_ENABLED=false` and run `python -m app.cli.purge_public_workspaces --all --confirm` + `--check --assert-clean`.
- [ ] Check the session cookie attributes, protected writes with CSRF, and denial of an unauthorized origin and another facility's records.
- [ ] Complete a synthetic multi-role journey from intake to handover and verify authoritative polling recovery.
- [ ] Record failures, known limitations, reviewer, and rollback revision.
