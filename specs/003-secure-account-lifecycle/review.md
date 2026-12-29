# Independent reviewer walkthrough · 003 · Secure account lifecycle

**Criterion** SC-003 (T033) · **Branch** `feature/003-secure-account-lifecycle` · **Status** **OPEN — Awaiting actual human reviewer execution**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate reviewer participation, observations or sign-off. SC-003 is satisfied only when **two independent authorised human reviewers** complete this walkthrough using redacted, synthetic outputs and record their findings below.

## Review boundary and privacy rules

- Inspect only synthetic test outputs, redacted responses, audit metadata (`audit_logs` decision codes and `request_id`), OpenAPI schema ([account-lifecycle.openapi.yml](contracts/account-lifecycle.openapi.yml)) and [evidence.md](evidence.md).
- Verify that zero raw passwords, session tokens, reset links/tokens, TOTP secrets, recovery codes or foreign personal details appear in responses, logs or audit rows.

## Exercise 1 — Explain direct patient registration, shared-phone isolation and single-use recovery (US1 / US2)

Review the synthetic verification outputs in [evidence.md](evidence.md) for:
1. Two independent patients registering with the exact same E.164 family phone (`+201012345678`) and entering immediately without staff review.
2. Unresolved legacy `pending_review` account remaining blocked (`403 pending_review`) while an approved legacy account signs in and rehashes PBKDF2-SHA256 transparently.
3. Neutral `202` recovery responses for known vs unknown emails, fail-closed `503` when delivery is unconfigured, and the 20 paired concurrent recovery trials where at most one succeeds and both old device cookies fail immediately on a second replica.

Ask each reviewer to explain in their own words:
1. How does the system guarantee two relatives sharing one phone never gain access to each other's profile or sessions?
2. Why does `PATCH /api/v1/me` reject role/status fields (`422`) and stale revisions (`412`)?
3. How do atomic challenge consumption (`FOR UPDATE`), `auth_version` increment and live session rechecks guarantee single-use recovery and immediate cross-replica revocation?

## Exercise 2 — Identify the safe response to Scenario 3 (US3 — privileged step-up)

Review the Scenario 3 test path (`test_mfa_elevation.py` & `evidence.md`):
1. A privileged `staff` operator signs in with password only and requests `/api/v1/auth/elevated/verify`.
2. A `patient` user enrols and verifies optional patient MFA and requests `/api/v1/auth/elevated/verify`.
3. The privileged operator enrols TOTP, verifies step-up (rotating their session and revoking the pre-elevation cookie), succeeds on `/api/v1/auth/elevated/verify`, then tests stale MFA expiry (>15 min) and single-use recovery code fallback after factor loss.

Ask each reviewer to explain in their own words:
1. What is the safe system response when a password-only privileged operator requests an elevated action (`403 mfa_required` with audited denial)?
2. Why does a patient session fail (`403 forbidden`) even when optional patient MFA is active?
3. How does session rotation on elevation prevent pre-elevation cookie reuse, and why must a lost second factor use a single-use recovery code under the matching audience rather than an administrative bypass?

## Reviewer sign-off record (leave blank until actual human execution)

| Reviewer | Role / independence check | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
