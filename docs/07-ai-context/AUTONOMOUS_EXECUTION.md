# Autonomous execution protocol

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Autonomous execution policy; not implementation evidence.

## Mission and authority
Deliver the synthetic P0 prototype end-to-end with minimal human interruptions. The v4 master plan controls domain, safety and architecture; existing reviewed design contracts and T01–T15 control correctness. This policy supersedes only previous one-task-at-a-time execution guidance and the local-only delivery order, not safety, task dependencies or organizer rules. The repository is public: check publication permission as well as coding permission. No pre-event code if prohibited. If permission is unavailable, conduct read-only review and prepare only permitted planning work.

## Continuous loop
1. Inspect Git, working tree, remote, open PRs, task tracker and execution state. Never overwrite other work.
2. Select dependency-ready work packages; establish acceptance tests and ownership. Timebox planning; resolve ordinary implementation choices using documented defaults and record meaningful decisions.
3. Implement in small coherent changes, test, debug and repeat. Commit and push actual tested increments to a scoped branch; open draft PR early, then mark ready after gate. Never commit secrets or unrelated edits.
4. Review own diff; obtain independent review and CI before merge. Work on independent dependency-ready branches while review runs. Do not fabricate reviews or bypass rules.
5. Update tracking and execution state in the same PR/checkpoint; re-read merged state before starting dependent work. Continue across packages until P0 passes, a blocking permission/safety issue occurs or the environment limits execution. Do not stop after each DEV task.

## Escalation
Autonomously resolve ordinary bugs, tests, dependency pinning, responsive layout, fixture wiring and compatible internal refactors. Escalate organizer/hosting account authorization, credential/billing needs, changes to clinical or privacy policies, architectural deviations, destructive operations, unresolved safety-critical failures and required human review. Record blocked lanes; continue unrelated authorized work. Never pretend an agent runs outside its actual runtime. Persist recovery state before context/session exhaustion.

## Public demo checkpoint
As soon as a functional presentable synthetic slice passes the early demo gate, establish a stable public URL under the project owner's authorized hosting account. Keep a separate stable submission deployment from disposable branch preview URLs. Prefer a real thin vertical slice; if backend is not ready, a bounded interactive fixture-only preview is permitted, unmistakably labeled and isolated from live endpoints. Never equate this checkpoint with P0 acceptance. See WORK_PACKAGES and QUALITY_GATES.
