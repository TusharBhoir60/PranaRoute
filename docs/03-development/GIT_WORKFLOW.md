# PranaRoute — Git and collaboration workflow

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed execution specification; not implementation evidence.

**Authority:** [MASTER_PLAN](../01-planning/MASTER_PLAN.md) (v4), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [MODULE_SPECIFICATIONS](../02-design/MODULE_SPECIFICATIONS.md). Batch 01–02 technical contracts control behavior. Execution IDs, branch names, task estimates and commands below are proposed team conventions. Synthetic demonstration only; check organizer pre-build permissions before implementation.

## 1. Repository conventions

Canonical public repository: https://github.com/TusharBhoir60/PranaRoute. Verified empty at policy preparation; confirm state before writing. Require protected `main` where supported, scoped feature branches and one integrator. One authorized initial bootstrap commit is permitted only if empty. Confirm actual remote/permissions and event rules before creating or publishing code. No public sharing of secrets, patient data, licensed datasets or event-prohibited prebuild. Track only files within task scope; avoid force pushing or destructive resets on shared branches.

| Branch pattern | Purpose |
|---|---|
| `feat/dev-017-atomic-accept` | Feature task |
| `fix/dev-028-expiry-race` | Regression or blocker |
| `docs/dev-006-api-contract` | Documentation/contract change |
| `test/dev-016-capacity-race` | Test-only task |

Commit message convention proposed: `feat(coordination): allocate bundle atomically (DEV-017)`; types feat, fix, test, docs, chore, refactor. Each commit has a single coherent intent. Commit lockfiles with dependency changes and migration with affected model changes. Never stage `.env` or DB volumes; inspect staged diff.

## 2. Typical task workflow (templates)

```sh
git status --short --branch
git fetch origin
git switch main
git pull --ff-only origin main
git switch -c feat/dev-017-atomic-accept
# Edit, run applicable tests, review changes.
git diff --check
git diff
git add <explicit-reviewed-paths>
git diff --cached
git commit -m "feat(coordination): allocate bundle atomically (DEV-017)"
git push -u origin feat/dev-017-atomic-accept
```

Do not run fetch/pull/push until remote and permissions confirmed; do not discard local edits. Integrator uses merge commits or authorized rebase merges to preserve meaningful commits, after actual required review and green CI. Never bypass checks or fabricate approval. Resolve shared DTO/migration conflicts with owners, not blind ours/theirs. Never rewrite protected history. Use `git revert` of reviewed merge when appropriate; database rollback requires separate migration/data safety review, not just Git revert.

## 3. Review and CI gate

Open real draft PRs early and update them as work proceeds. See [QUALITY_GATES](../07-ai-context/QUALITY_GATES.md) for mandatory rules and early public deployment checkpoint.

PR template:

```text
DEV-ID, MS-ID, FR/NFR/M/T references:
Scope, changed files, migration/contract impact:
Expected state transitions / invariants:
Tests run with commands, versions, exit codes, evidence:
Security/privacy/fixture provenance checks:
Known limits, rollback and next task:
Reviewers and merge decision:
```

Require peer review for auth, capacity, expiry, migrations and privacy (A/D cross-review proposed). Shared contract owner signs schema changes; regenerate/mock parity and downstream tests before merge. CI proposal: backend lint/type check as configured, unit/API tests, real PostgreSQL integration/concurrency; frontend lint/typecheck/unit/build; secret scan and migration smoke. Until CI exists, run equivalent local checks and attach evidence. A failed required check blocks merge/release; no assertion that CI is configured now.

## 4. Freeze and handoff

At MS05 mark passing P0 commit only after all mandatory gates; proposed tag `demo-p0-v0.1` created only when verified. At hour 16 freeze features, optional code behind disabled flags or removed if not passing. Proposed final tag `demo-v0.1.0` after rehearsal, record exact SHA, dependency versions, fixture/seed, commands, limitations and local demo backup. No production release. If time expires with blockers, mark incomplete and preserve safe demo subset. Git history is not a substitute for test evidence. See [ROADMAP](ROADMAP.md) and [DEVELOPMENT_GUIDE](DEVELOPMENT_GUIDE.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 03 execution plan; no code or test execution claimed |
