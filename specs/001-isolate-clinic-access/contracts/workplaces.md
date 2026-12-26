# Workplace directory contract · v1 proposal

Both operations require a live named session. No shared API keys. Responses are private and no-store with X-Request-ID. No endpoint accepts a user ID or role from the caller.

|Operation|Successful result (200)|Decision|
|---|---|---|
|GET /api/v1/me/workplaces|items array of clinic_id, branch_id (UUID), clinic_label and branch_label (each {ar,en}), permitted role codes for this branch only|Only active self assignments. Empty array when no grants. Stable order by clinic_id then branch_id.|
|GET /api/v1/clinics/{clinic_id}/branches/{branch_id}/roster|clinic_id, branch_id, branch_label, items array of assigned staff display_name, role label and stable public staff reference|Require roster.read and active scope. No emails, patient data or memberships in other practices.|

Page with limit 1–50 (default 20) and opaque cursor bound to actor, query and permission revision. Return next_cursor or null, never an unfiltered total. Reject stale cursor with 409 scope_changed. Validate both UUIDs. A URL is only a requested context. Revalidate on every page. Deduplicate users with multiple matching roles within this branch.

Errors use `{"error":{"code":"not_found","message":"Unavailable"},"request_id":"…"}`. Return 401 for invalid session, identical 404 for absent and inaccessible roster, 422 for malformed input, 503 for unavailable policy or required audit. No private body on failure. Log denied attempts without storing the supplied foreign record. No new write contract.
