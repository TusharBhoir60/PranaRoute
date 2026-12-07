# Quality gates and release policy

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Autonomous execution policy; not implementation evidence.

## G0 — Authorization and repository
Organizer permits current coding/publication scope; named owners and contract owner recorded. Verify remote and no existing unrelated edits. If remote has no commit, one permitted initial documentation/bootstrap commit is the only exception to branch+PR rule. Configure or request owner to configure branch protection after main exists; require PR review and actual CI checks when supported. Never claim protection exists before verifying.

## G1 — Every PR
Scoped branch off verified base, reviewed diff, meaningful Conventional Commits with DEV IDs; lockfiles, migrations and tests included as appropriate. Run configured lint, typecheck, unit/integration tests and frontend build; secret scan and git diff --check. Backend real PostgreSQL service in CI for relevant integration tests. Record actual CI check IDs/status and local commands. PR description includes task/requirements/tests, impact, screenshots for UI, known limits, rollback and reviewer. Failed checks or unresolved required review block merge. Use merge commits or authorized rebase merge to preserve coherent commits; no blanket squash unless explicitly agreed. Never bypass branch rules, fabricate checks/reviews, force push or rewrite shared history. If review unavailable, keep draft/open and proceed on independent work.

## GE — Early submission URL (not P0 acceptance)
Approved hosting account and public demo permission; successful production build, stable project URL (not expiring preview), HTTPS, check in clean unauthenticated browser and mobile viewport. A clear landing page and meaningful synthetic scenario interaction; visible not-for-clinical-use notice and explicit fixture vs integrated mode. No PII entry, real dispatch, public mutation of shared data, open admin functions, secrets or real hospital availability claims. Test refresh/navigation and failure paths. For backend-enabled preview check readiness, scoped auth, isolated synthetic data, and endpoint abuse limits. Record actual URL, release commit, deployment ID, date, smoke commands/browser observations and limits. If inaccessible do not call it ready. Keep last healthy version and rollback path. Only submit actual verified URL; repository URL may be provided separately if accepted.

## GP0 — Full MVP
Require T01–T09, forced T10, T11 snapshot/poll, T12–T14 incl fixture routing; optional T10 routine swap/T15 if enabled. Verify 20 competing attempts for one bundle against real PostgreSQL, exactly one active hold; no partial allocations, late accept or double handover. No simulated green results. Record exact counts and evidence. Review clinical-safety boundaries, auth scopes, stale/offline UI and capacity semantics. Rerun hosted smoke for integrated preview; local pass alone is not hosted verification. Never assert clinical or regulatory validation.

## GF — Final release
Freeze features at agreed cutoff; regression and rehearsal, tagged reviewed commit, backup local walkthrough and truthful limitations. Keep stable URL; promote only tested builds and use rollback if smoke fails. A deployed preview is not a clinical production system. No P1 before GP0; no real pilot without separate approval and review.
