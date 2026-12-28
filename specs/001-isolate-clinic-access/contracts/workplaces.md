# Workplace directory contract · v1 proposal

See the [OpenAPI additions](workplaces.openapi.yml) for the two registered GET operations.

Require a named legacy staff bearer verified by the [credential bridge](../data-model.md). No shared keys, caller identity, roles or scope overrides. Both GETs return UTF-8 JSON, Cache-Control no-store and X-Request-ID. Accept-Language selects ar-EG or en-EG for safe messages. Labels always contain both `{ar,en}` strings.

|Operation|200 fields in addition to next_cursor and permission_revision|Decision|
|---|---|---|
|GET /api/v1/me/workplaces|items of {clinic_id, branch_id, clinic_label, branch_label, role_codes}|Self-only discovery before selection. One entry per active permitted pair, sorted by clinic then branch UUID. Sorted distinct active role codes for that branch only. Empty array for no assignments.|
|GET /api/v1/clinics/{clinic_id}/branches/{branch_id}/roster|clinic_id, branch_id, branch_label, items of {public_staff_ref, display_name, role_labels}|Explicit active pair, matching membership and live roster.read. One entry per active staff member assigned there, ordered by clinic-local public UUID. Only branch role labels sorted by code. No contact data, other assignments or patient information.|

Validate both path UUIDs. Accept only limit (integer 1–50, default 20) and cursor. Return next_cursor as an opaque signed continuation or null. Bind operation, actor, session, selection, locale, query, last ordered key and opaque permission_revision string from the [revision rules](../data-model.md). Never return counts. Reauthorise each page before comparing a valid cursor. A changed binding with continuing access requires a fresh first page. Revocation takes precedence over a conflict. Clients discard obsolete pages on switch.

## Failures and evidence

Use `{"error":{"code":"not_found","message":"Unavailable"},"request_id":"…"}`. Correlate with the header, never echo private input. For matched operations check identity first (401 unauthorized including invalid link), syntax (422 validation_error including malformed cursor), scope (identical 404 not_found for missing and inaccessible roster), then continuation (409 scope_changed). Keep status, message, headers and shape identical for both 404 cases apart from correlation. Never distinguish denial by counts.

The backend commits minimal evidence before either disclosure. On denial release any failed transaction and connection first, then commit a separate restricted audit even for unmatched identity or invalid input. Use verified scope only. No raw paths, guessed foreign identifiers, tokens or contents in logs. Policy or required audit outage overrides the normal result with 503 unavailable and no private body. Record and reconcile evidence gaps, never fabricate successful audit. No write endpoint.
