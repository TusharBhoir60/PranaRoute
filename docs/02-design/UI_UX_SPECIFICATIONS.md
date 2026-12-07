# PranaRoute — UI/UX and role-screen specifications

**Version:** 1.0 | **Date:** 2026-12-07 | **Status:** Proposed technical contract; not implemented or validated.

**Authority:** [v4 MASTER_PLAN](../01-planning/MASTER_PLAN.md), [REQUIREMENTS](../01-planning/REQUIREMENTS.md), [CONSTRAINTS](../01-planning/CONSTRAINTS.md), [PROJECT_SCOPE](../01-planning/PROJECT_SCOPE.md). All examples are synthetic. New contract choices below require team review before implementation; no real clinical use.

## 1. Design goals

Single responsive application, English first; externalize strings for later Marathi/Hindi. Persistent DEMO — SYNTHETIC DATA label, no live emergency claim. Crew mobile-first, hospital/dispatch desktop/tablet-first. No driver interaction while driving. Intake target <20 seconds as an unverified usability goal, not measured result. No mandatory typing step for urgent override. Clear high-contrast text, large targets (proposed 44 CSS px minimum), keyboard focus, accessible names, status text with icons; do not rely on color alone. No automated medical treatment prompts. Original slide 8 mockups inspire layout only; v4 controls behavior.

## 2. Navigation and permissions

| Route | Role | Purpose |
|---|---|---|
| /login | all demo accounts | sign in, demo warning |
| /crew | CREW | assigned incidents, intake/resume |
| /crew/incidents/:id | assigned CREW | decision, route, coordination, arrival |
| /dispatch | DISPATCH | active incident overview, map, exceptions |
| /dispatch/incidents/:id | scoped DISPATCH | ranking explanation, assist requests |
| /hospital | HOSPITAL | own requests, capacity pulse, incoming patients |
| /hospital/requests/:id | own HOSPITAL | response, pre-alert if authorized, handover |
| /admin | ADMIN | fixture reset, diagnostics; optional simulator |

Route guards only UX; API enforces scopes. No admin bypass of clinical permissions. On logout clear query and IndexedDB scoped caches. Session expiry prompts sign in and hides sensitive state; manual coordination remains visible.

## 3. Crew screen (FR-01–09)

```text
[DEMO MODE] [Connection / last sync] [Incident ref]
[Clinician-entered pathway + acuity] [Origin] [Optional vitals]
[Recommended candidate | ETA | ETT | quality + source age]
[Why this hospital? | fallback assumption | exclusion reasons]
[Alternative 1] [Alternative 2] [Manual/stabilization option]
[Route schematic / hazard and source]
[Selected destination] [Request status and expiry] [Hold status]
[Confirm destination / request] [Start transport]
[Clinical override / manual coordination] [Record arrival]
```

Intake prefilled by dispatch where possible; crew confirms. No auto diagnosis or clinical acuity derivation. Missing vitals never block ranking. If no known suitable facility, show manual/stabilization pathway, not empty screen. Why card separates travel, expected door time, readiness age/source/quality, fallback assumption and exclusion reason; show no finite ETT when unresolved. Ranking recommendation never labeled reserved. Confirm selected destination then request; start transport allowed independently. Alternate offer requires crew choice, only shows held after server transaction succeeds. Override: one action then optional coded reason (capture later if needed); forced diversion immediate unconfirmed. Show route geometry with hazard and provenance, not asserted flood-safe navigation. P0 schematic; P1 cached route if validated.

## 4. Dispatch screen (FR-08–11)

Desktop two-panel: incident list and map/schematic, selected detail pane. Show current selected vs recommended destination, age/source, pending timer, hold effective status, active risk, timeout and diversion alerts, manual coordination action. Create/prefill incident for assigned crew; view ETT explanation and alternate exclusions, assist request only under policy. Do not remotely change vehicle destination without explicit approved authority. Scenario hazard changes admin-controlled; if dispatcher UI includes simulation toggle, require authorized demo permission and clearly label. Filters active/closed, unconfirmed, at-risk; no bulk clinical export. Map legend distinguishes synthetic route/closure, unknown/stale location.

## 5. Hospital screen (FR-03/05–07/10/12)

Own facility only. Incoming request queue shows request kind, expiry, required demo resource bundle, capacity status and permitted metadata; accept/decline controls use server versions, disable duplicate submission, show conflict with refresh. Alternate requests show conditional offer, not confirmed hold. Selected authorized receiving pre-alert includes incident ID, clinician-entered syndrome/acuity, optional minimum synthetic vitals, observation age, ETA, preparation coordination status; no direct identifiers, no drug/treatment instructions. Readiness pulse inputs count/status, observation time, source; no inferred readiness from acceptance. Arrival acknowledgment distinct from handover; handover button shows accounting outcome and closes clinical view when no longer authorized. Hospital cannot open another facility's request, including deep links and WebSocket history.

## 6. Shared display states

| State | UI copy/behavior |
|---|---|
| Candidate | Recommended candidate — not reserved |
| PENDING | Awaiting hospital response; countdown; transport may proceed |
| ACCEPTED_OFFER | Conditional offer — no resource held |
| ACTIVE, fresh and not at risk | Hospital-confirmed resource hold until [server expiry], still not treatment guarantee |
| At risk | Capacity changed — contact hospital/dispatch; do not assume readiness |
| Expired/revoked/released | Hold no longer active; unconfirmed coordination |
| No connection | Last updated [time] — current hold not verified |
| 409 | State changed; refresh; never show optimistic hold |
| 503 | Service unavailable — manual coordination, no new confirmation |
| No route | Route unavailable — no ETA estimate |
| Missing/conflicting report | Unknown/low quality; request verification |
| No definitive candidate | Manual coordination / clinician-directed stabilization |
| Unreconciled handover | Handover recorded; resource accounting needs review |

Quality and acknowledgement separate. Browser countdown uses server-time offset and refresh, not authority. Disable only unavailable software actions, never imply ambulance must stop. No green live status for cached data. Data freshness visible on every card. All destructive demo reset actions require explicit confirmation.

## 7. UI integration and acceptance

TanStack Query scoped query keys by actor, incident/facility; mutations invalidate related snapshots. Store no secret or full clinical payload in logs/local storage. On stale version refresh; retry same idempotency key only for uncertain outcome, not altered payload. Display event-driven invalidation or polling. Test mock DTOs against OpenAPI, role isolation, 20-second intake rehearsal, keyboard and mobile layout, failed accept and expired request, disconnect/reconnect, forced diversion, handover. P0 three screens with local fixture geometry; P1 polished map/cache; family page, multilingual voice and native app P2. T01,T06,T09–T14. [API_SPECIFICATIONS](API_SPECIFICATIONS.md), [DATA_FLOW](DATA_FLOW.md).

## Revision history

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-07 | Initial technical design from v4 and Batch 01 |
