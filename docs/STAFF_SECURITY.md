# Named staff authentication and operational metrics

The existing internal console supports named accounts when STAFF_AUTH_MODE=named.
In that mode the shared STAFF_REVIEW_TOKEN is rejected even if configured.
Legacy mode remains the default for backward-compatible local demos; it is not
an appropriate production access boundary. No existing environment or account
was changed during development.

## Roles

| Role | Read support queue | Update support cases | Manage patient accounts | Read metrics |
|---|---|---|---|---|
| viewer | yes | no | no | no |
| support | yes | yes | no | no |
| admin | yes | yes | yes | yes |

The backend enforces every permission independently of the browser. Passwords
use the existing salted PBKDF2 hashing; bearer sessions are stored as hashes,
expire in eight hours and are revoked on logout or staff deactivation.
Staff login uses the existing per-identifier throttling logic (five failures).
Named mutations and login/logout record staff identity and request ID in a
separate audit table. The existing general audit records are retained.
The console holds the session in memory only; locking clears local data and
attempts server logout. Server-side expiry still applies if the network fails.
The public patient proxy does not expose staff endpoints.

## Explicit provisioning (operator action; not executed)

Point PATIENT_DATABASE_URL at the intended isolated database and verify it
before running these commands from the repository root. The CLI prompts for
the password rather than taking it as a command argument.

    python deployment/manage_staff.py create example-admin --role admin
    python deployment/manage_staff.py disable example-admin

After provisioning, configure STAFF_AUTH_MODE=named in the approved deployment
environment and keep the internal staff service behind TLS and network access
controls. Do not reuse production credentials in a synthetic environment.

GET /staff/ops/metrics requires an admin bearer session in named mode. It
returns response-status class counters, uptime and graph/database readiness
for the current process, without patient identifiers, message text or secrets.
Counters reset on restart; this is not distributed monitoring.

## Verification and remaining limitations

Local full pytest: 167 passed, two existing warnings. Focused staff backend:
3 passed. Staff browser suite: 2 passed with mocked API responses. Named roles,
legacy-key rejection, expiry, revocation, deactivation, throttling, identity
audit and admin-only metrics were exercised against isolated SQLite storage.
Hosted CI for this revision is pending.

Production remains gated on named-mode rollout, actual staff provisioning and
role approval, MFA/account recovery, stronger distributed rate limiting,
audit atomicity and retention/access policy, TLS and network restrictions,
centralized monitoring/alerts, persistent staging and production approval.
