# Shell interaction contract · v1

Use the [typed fixture model](../data-model.md) and [component library](../../../docs/master/COMPONENT_LIBRARY.md). No HTTP. The 77 routes are consumers. Exercise W01–W14 samples only. Hide everything outside the approved slice.

## Inputs and events

Require translated name, description, direction, current state, display capabilities and stable focus anchor. Public search, patient self-review, staff branch roster and platform oversight have separate route lists and purposes. A capability controls display only. Reject private results with missing or conflicting authority even when a control is visible. Bind simulated responses to the original read key. Staff fixtures use the 001 v1 bilingual labels, UUID pair, opaque permission_revision mapped to Scope.revision and error.code with request_id. No live integration dependency.

|Trigger|Effect|Focus and feedback|
|---|---|---|
|Select via pointer or keyboard|Emit select once for an enabled option. Calendar and chronological list share the same opaque choice.|Keep focus on the option. Announce the branch-local time and fee.|
|Change language|Change lang, dir, title and text together. Preserve still-safe choices, scroll, expiry and caret. No submit, cancel or confirmation.|Restore logical focus. Isolate mixed names, phones, prices and references. Keep all six Arabic plural forms.|
|Open row, close or Escape|Name the modal, make background inert, contain Tab in both directions. Warn before voluntary draft loss. Emit cancel once on accepted dismissal.|Focus heading or first field on entry. Restore trigger, next visible row or list heading in that order if still authorised.|
|Confirm|Require fresh permitted review, known fee, unexpired terms and explicit activation. Emit confirm once, lock repeats including double tap and Enter.|Announce pending once. Only matching receipt yields labelled sample success. Present changed terms for new review.|
|Switch, revoke, expire or logout|Clear before paint, advance generation and ignore obsolete completions in both directions. Never restore private content via Back.|Focus the current safe heading. Offer retryRead for the new authorised scope only, otherwise sign-in or safe navigation.|

## Results and recovery

Map codes to local copy. Never display raw exceptions, foreign references or backend messages. Use one announcement per transition and persistent text plus symbols. Focused summaries must not also fire duplicate alerts.

|Result or fixture|Presentation and permissible next action|
|---|---|
|Loading / empty|Mark region busy and hide skeletons from assistive technology. Clear busy on settlement. Distinguish no data from no match, offer reset only for filters.|
|422 validation_error|Focus linked error summary and associate inline correction with the named field. Preserve safe input. No automatic submit.|
|401 unauthorized|Clear private state, show expired view and sign-in destination.|
|403 denied or 404 not_found|Same neutral unavailable view for absent and inaccessible data. Clear details and return to safe navigation.|
|409 scope_changed or stale terms|Clear obsolete selection and results. Reload permitted choices and require fresh review.|
|503 unavailable, offline or unknown read error|Withhold private results. Offer explicit scoped retryRead when available. Suppress writes offline. Unknown codes use generic localised text and a safe reference.|
|Uncertain confirmation|Show unknown outcome. Emit checkStatus only on explicit request for the same scoped review reference, including after a locale change. No repeat confirmation until resolved.|
|Verified sample success|Announce once and show a persistent sample receipt with the original selection, date, zone, fee and reference.|

Proposed frozen examples for owner review include “غير متاح” / “Unavailable”, “انتهت الجلسة” / “Session expired” and “تحقّق من الحالة” / “Check status”. The fixture may hold a decision code and correlation in memory only. The owning backend must authorise every sensitive operation, commit minimal evidence before disclosure and preserve denials independently of rollback. Missing required audit yields unavailable. The shell never creates or substitutes an audit record.

## Acceptance

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Patient targets ≥48 CSS px, compact desk ≥36 with ≥8 gap and touch ≥44. Apply the larger overlapping minimum. Require full destination labels, RTL and LTR, screen reader feedback, keyboard return, 200% zoom and 50% copy expansion.
