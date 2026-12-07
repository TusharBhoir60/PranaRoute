# PranaRoute — Synthetic demo user guide

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed operations/repository documentation; application not verified.

**Authority:** [UI_UX_SPECIFICATIONS](../02-design/UI_UX_SPECIFICATIONS.md), [API_SPECIFICATIONS](../02-design/API_SPECIFICATIONS.md), [MASTER_PLAN](../01-planning/MASTER_PLAN.md). Screens and actions describe intended behavior; exact controls are not yet verified. Not medical guidance or an emergency service. Only synthetic incidents and demo accounts may be used.

## 1. Access and roles

After approved local deployment, open the verified web endpoint (proposed `http://localhost:5173`). Sign in with your own assigned demo account, never another user's credentials. Ensure the DEMO — SYNTHETIC DATA banner is visible. Routes below are proposed; final app may require reviewed adjustments. Do not enter names, phone numbers, Aadhaar, ABHA, real records or real clinical measurements. No driver should operate the UI while driving.

| Role | Page | Allowed purpose |
|---|---|---|
| CREW | `/crew`, `/crew/incidents/:id` | Assigned incident intake, ranking, destination choice, transport and arrival |
| DISPATCH | `/dispatch`, `/dispatch/incidents/:id` | Prefill/monitor assigned incidents, assist coordination and exceptions |
| HOSPITAL | `/hospital`, `/hospital/requests/:id` | Own facility readiness, request response and authorized receiving pre-alert/handover |
| ADMIN | `/admin` or authorized demo CLI | Isolated scenario reset, configuration/diagnostics; no general clinical bypass |

Role scope is enforced by backend; UI route access alone is not permission. Sign out between role changes or use separate browser profiles to demonstrate parallel actors. Clear scoped caches on logout/session expiry.

## 2. Crew workflow

1. Open assigned synthetic incident or create an authorized demo incident. Confirm the dispatcher-prefilled location, clinician-entered synthetic suspected-STEMI pathway and acuity. Vitals optional. No automatic diagnosis, triage or treatment recommendation.
2. Request ranking. Read the recommended candidate, route ETA, ETT, data quality/source/age and explanation of fallback assumptions. Review up to two alternatives and excluded facilities. ETT is an illustrative forecast, not arrival or treatment guarantee.
3. Select the destination and confirm. Send a hospital request in parallel; transport may start independently of acknowledgement. A pending request expires at server-defined time (normally 60 seconds). Do not wait for software if necessary care or transport must proceed.
4. Monitor selected destination, request and hold status separately. Only a successful, current hospital-confirmed allocation is a hold. Read expiry and risk status. Do not confuse acceptance of an alternate offer with capacity.
5. On rejection, timeout or conflict, revalidate alternatives. Crew chooses whether to change destination; dispatch may assist. Alternate offer alone leaves destination unchanged. If safety-critical diversion is needed, crew can choose immediately unconfirmed, independent of routine thresholds. No automatic reroute or typing requirement should delay necessary travel.
6. Record arrival in the simulator. Hospital acknowledgement and handover are separate. Close after authorized handover; check accounting state. If no valid resource hold exists, the system records handover as unreconciled for authorized review rather than inventing consumption.

If suitability unknown or no definitive candidate, use the manual coordination or clinician-directed stabilization pathway shown; the application never supplies medical instructions. If no route available, no ETA is asserted. Call/manual controls in demo represent simulated coordination, not real emergency contact actions.

## 3. Dispatcher workflow

Create/prefill an assigned synthetic incident, review the crew assignment, monitor incident list and map schematic. Distinguish recommended facility from crew-selected destination. Inspect quality, request timer, capacity conflict, at-risk and diversion alerts. Assist authorized request creation under the policy and record exceptions. Never override a crew destination without approved authority. Synthetic hazard scenarios are admin-controlled unless a reviewed permission grants dispatch access. No bulk clinical export. If telemetry is stale, do not treat the map as live location.

## 4. Hospital workflow

Open own facility request list. Submit a readiness pulse only with synthetic staffed free counts, known status and actual demo observation timestamp; reception time is not a freshness replacement. Review request kind, remaining server time and resource bundle. Accept or decline once with authorized session; do not share accounts or alter hidden fields. A selected-destination accept runs atomic allocation; if capacity changed, expect conflict and no hold. An alternate accept creates a conditional offer only. Do not try to revive expired requests or grant capacity via UI workarounds.

Authorized receiving team can view minimal synthetic pre-alert: incident ref, entered pathway/acuity, optional allowed vitals and age, ETA. No direct identifiers; other facilities cannot see clinical payload. Record preparation/arrival acknowledgement if implemented, then complete handover once. The transaction consumes a valid hold and decrements free count once. Unconfirmed handover is separately reconciled under reviewed policy. Release or renew only through authorized actions and valid server versions; a GPS ping never renews automatically.

## 5. Status legend

| Display | Meaning and operator action |
|---|---|
| Candidate / recommended | Not reserved; review explanation |
| PENDING | Hospital response outstanding; transport not gated |
| ACCEPTED_OFFER | Conditional alternate offer; no physical resource held |
| ACTIVE and fresh | Resource bundle held until server expiry; not treatment guarantee |
| AT_RISK | Capacity changed; coordinate and review; no presumed readiness |
| REJECTED / TIMED_OUT / CAPACITY_CONFLICT | No new hold; revalidate fallback or manual plan |
| EXPIRED / RELEASED / REVOKED | Hold no longer active; verify current destination/coordination |
| Unknown or stale | Evidence insufficient; request verification |
| Disconnected | Last known timestamp; live hold not verified |
| Route unavailable | No reliable ETA; manual routing in demo |
| Unreconciled handover | Handover recorded; resource accounting review pending |

The browser timer is informational. After reconnect or conflict, fetch current server state; do not reuse stale commands or trust an old success response. P0 requires snapshot/poll recovery and stale labeling; optional P1 caching is not a promise of offline navigation or live rerouting.

## 6. End of session

Log out; verify scoped data is cleared. Use admin reset only with explicit confirmation that the target is the isolated demo database. Preserve evidence first; never reset another participant's scenario without coordination. Report unexpected results with sanitized request/correlation reference, role, timestamp and expected behavior to team operator. See [TROUBLESHOOTING](TROUBLESHOOTING.md). Real emergency use, real capacity claims and external message dispatch are outside scope.

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial Batch 07 documentation; no runtime evidence claimed |
