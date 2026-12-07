# PranaRoute — Troubleshooting and incident recovery

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed operations/repository documentation; application not verified.

**Authority:** [ENVIRONMENT_SETUP](../03-development/ENVIRONMENT_SETUP.md), [API_SPECIFICATIONS](../02-design/API_SPECIFICATIONS.md), [DATABASE_SCHEMA](../02-design/DATABASE_SCHEMA.md), [SECURITY](../../SECURITY.md), [RISK_REGISTER](../04-quality/RISK_REGISTER.md). Proposed runbook for future implementation. Do not apply production fixes, use real data or bypass safety controls.

## 1. Triage order

1. Identify scope: one browser, one role/incident, optional transport, backend, database or all services. Confirm DEMO mode and isolated environment. Stop the affected path if a safety/privacy invariant may be violated.
2. Record actual revision, fixture/scenario version, feature flags, UTC time, actor role, sanitized correlation ID, expected/actual behavior and last successful action. Do not capture secrets or clinical payloads.
3. Check local health and persisted snapshot before retry. Determine whether mutation committed; do not assume timeout means rollback.
4. Use the least destructive action; preserve unrelated user work and DB state. Notify A/D or relevant owner. Record issue and regression evidence.

## 2. Environment and startup

| Symptom | Check | Safe response |
|---|---|---|
| Docker unavailable | daemon, version, permissions, disk/memory | start approved daemon; no untrusted install scripts |
| Port already in use | actual service bind and process owner | coordinate port change/proxy config; never kill unknown process |
| DB not ready | service health, intended DATABASE_URL, migration state | restore connectivity; no new allocations until healthy |
| Migration fails | target DB, current/head revision, error and migration owner | stop writes; reviewed forward fix or approved recovery, not blind downgrade |
| Seed fails | demo-only guard, schema/manifest validity, stable IDs | fix fixture validation; no forced reset of unknown target |
| Web/API mismatch | proxy, origin, DTO parity, build revision | align reviewed versions, rebuild; no disabling CORS/CSRF |
| Dependency build fails | actual Python/Node versions and lockfiles | use verified pins, log changes, avoid arbitrary upgrades during freeze |

Proposed diagnostic commands after scaffold exists:

```sh
git status --short --branch
git rev-parse HEAD
docker compose ps
docker compose config --quiet
docker compose logs --tail=100 backend
# Review logs locally and redact any secrets before sharing.
docker compose run --rm backend alembic current
docker compose run --rm backend alembic heads
```

Only run database checks against the intended environment. Never use `down -v`, delete volumes, force reset Git or run migrations on another DB to fix a demo. Preserve evidence first. See [DEPLOYMENT_GUIDE](DEPLOYMENT_GUIDE.md).

## 3. API, authorization and coordination

| Symptom / response | Interpretation | Operator response |
|---|---|---|
| 401 | session absent/expired | clear scoped cache, sign in with assigned demo account |
| 403 / object-scope denial | role/assignment not authorized | verify intended identity; do not grant broad admin rights as workaround |
| 404 | absent or concealed object | refresh authorized list; do not probe foreign IDs |
| 422 | invalid DTO or missing required precondition | compare reviewed contract; correct fields, do not remove validation |
| 409 stale revision/version | another state change won | fetch current snapshot, re-evaluate command with fresh version and key if new intent |
| 409 expired request/hold | server expiry reached | no revival; revalidate destination and new request if appropriate |
| 409 capacity conflict | full bundle unavailable | no partial allocation; show fallback or manual coordination |
| 409 idempotency mismatch | key reused with different request body | don't replay altered body; refresh and use new key for distinct authorized command |
| 429 if configured | rate limit | respect configured retry interval; inspect repeated requests, no bypass |
| 503 / connection loss | authority unavailable or result uncertain | no new confirmed state; restore connectivity, refresh; same key only for valid identical retry |

Review [API_SPECIFICATIONS](../02-design/API_SPECIFICATIONS.md) for exact error codes and versions after contract freeze. A successful HTTP response can be an alternate offer, not a hold. Persisted server state and current effective expiry determine display. Do not clear idempotency records or insert manual holds to repair a retry.

## 4. State and data inconsistencies

| Issue | Check | Required response |
|---|---|---|
| Two active holds for one incident or overallocated bundle | real DB records, transaction paths, lock ordering, idempotency | stop affected workflow; preserve evidence; fix and rerun T04–08, no blind record deletion |
| Capacity drops below obligations | distinguish external drop from allocator race | flag affected active commitments at risk, block new holds, authorized reconciliation |
| Hold appears active after expiry | compare server time and read predicate, not browser timer | refresh, fix expiry logic; no renewal of expired hold |
| Offer displayed as held | DTO and role view | stop false confirmation; require selected destination transaction |
| Old destination after alternate accept | offer is conditional | expected until crew confirms; never auto-switch |
| Failed optional atomic swap | old valid hold must remain | check rollback and new capacity; disable optional feature if invariant fails |
| Handover count unexpected | hold consumed vs physical free count, duplicate commands | reconcile authorized records, no repeated decrement; unconfirmed cases marked unreconciled |
| Old report appears fresh | observed vs received time, source version | reject stale authoritative update; show unknown/conflict and request verification |
| ETT surprising | capability gate, units, age+ETA, fallback path, policy version | compare T02/T03 numeric fixtures; no fake finite ETT without fallback |
| Route unavailable | fixture/provider, closure snapshot, geometry provenance | show no ETA and manual path; no invented route, no public tile bulk cache |

For suspected allocation violations, check only through approved read-only diagnostics and owner-reviewed transaction analysis. Do not manually adjust resource counts without a documented authorized reconciliation. No Redis fallback allocator. T04 requires real PostgreSQL concurrent transactions; a serial UI demo is insufficient.

## 5. Event, connection and cache recovery

If WebSocket stops, use scoped polling. Compare event sequence and state version; on gap/out-of-order signal fetch authoritative snapshot and resume from its cursor. Deduplicate committed notifications. Hospital role uses scoped list/snapshot polling or minimal authorized notifications, not unrestricted event history. If optional Redis down, continue DB-backed polling; do not treat Redis health as capacity authority. If DB down, no new hold may be confirmed.

Disconnected UI shows last sync timestamp and no verified current hold. Do not replay stale acceptance, destination or renewal commands blindly. On reconnect, authenticate again if necessary and revalidate commands. Clear scoped cache on logout/session expiry. Optional P1 route caching is last-known geometry only, not live navigation. If sensitive data remains in cache/logs, stop affected flow and follow SECURITY containment procedures.

## 6. Escalation and evidence

| Severity (proposed operational triage) | Examples | Response |
|---|---|---|
| Stop / P0 | auth leak, real data, duplicate allocation, false live hold, transport-blocking logic | stop affected demo; private owner review; mandatory regression before resume |
| P0 blocker | DB unavailable, mandatory test failing, no local scoped login | mark affected work BLOCKED; restore safe path or label incomplete |
| P1 feature issue | GraphHopper unavailable, optional cache/simulator failure | disable feature, retest P0, disclose limitation |
| Noncritical | cosmetic layout or non-safety usability issue | log, prioritize after mandatory gates |

Escalation labels are proposed shorthand, not replacements for the existing risk/issue IDs. Link [ISSUES](../06-tracking/ISSUES.md), [PROGRESS](../06-tracking/PROGRESS.md), [SECURITY](../../SECURITY.md) and [SESSION_LOG](../06-tracking/SESSION_LOG.md). Record commands, actual results, root cause confidence, fix commit, regression evidence, unresolved risks and reviewer. A workaround does not close a defect without verified acceptance. Never use real patients or unsafe live operations to reproduce it.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 07 documentation; no runtime evidence claimed |
