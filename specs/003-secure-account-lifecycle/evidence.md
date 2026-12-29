# Verification evidence · 003 · Secure account lifecycle

**Branch** `feature/003-secure-account-lifecycle` · **Executed** 2026-12-28 · **Classification** Synthetic local verification only

## Environment and revision profile

| Field | Verified value |
| --- | --- |
| Base revision | `1665772` (`feature/001-isolate-clinic-access`) |
| Alembic migration head (single linear head) | `002_secure_account_lifecycle` (`001_workplace_directory` → `002_secure_account_lifecycle`) |
| Runtime | Python 3.12.16 (`caredesk-001-test-runner`), pytest 8.3.4, FastAPI, Pydantic, SQLAlchemy 2.0.38, psycopg 3.2.5, Alembic 1.14.1 |
| Disposable Feature 003 PostgreSQL 16 target | Container `caredesk-003-pg` (`postgres:16`, `-c caredesk.env=synthetic-003`, database `caredesk_003_test`, internal Docker network `caredesk-003-tests`, zero published ports) |
| Inherited Feature 001 PostgreSQL 16 target | Container `caredesk-001-pg` (`postgres:16`, database `caredesk_001_test`, internal Docker network `caredesk-001-tests`, read-only credential mount) |
| Isolation controls | `PYTHON_DOTENV_DISABLED=1`, per-test `identity_<hex32>` schema, non-owner `runtime_<hex32>` (`NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS`), forced RLS on all 13 scoped/identity tables, offline synthetic delivery sink, zero real credentials or outbound provider traffic |

## Automated test suite results

| Suite | Environment / profile | Passed | Failed | Skipped | Duration |
| --- | --- | ---: | ---: | ---: | ---: |
| `tests/secure_account_lifecycle` | Docker `caredesk-001-test-runner` on `caredesk-003-tests` (`caredesk-003-pg`, PostgreSQL 16) | 17 | 0 | 0 | 19.33 s |
| `tests/tenancy` | Docker `caredesk-001-test-runner` on `caredesk-001-tests` (`caredesk-001-pg`, PostgreSQL 16, upgraded to `002_secure_account_lifecycle` head) | 38 | 0 | 0 | 73.47 s |
| `tests/test_transactional_appointments.py` + `tests/test_shared_stores_postgres.py` | Docker `caredesk-001-test-runner` (SQLite backend; `CAREDESK_TEST_POSTGRES_URL` unset) | 8 | 0 | 0 | 2.18 s |
| Full non-PG backend baseline (`tests/` excluding `tenancy` & `secure_account_lifecycle`) | Docker `caredesk-001-test-runner` (`PYTHON_DOTENV_DISABLED=1`) | 202 | 0 | 0 | 30.22 s |
| **Combined total** | | **265** | **0** | **0** | |

## Scenario, SC-001 / SC-002, and T09 / T15 proof summary

| Verification area | Observed result |
| --- | --- |
| **US1 · Shared family phone & immediate registration (`FR-001`, `SC-001`)** | Two independent accounts registered with the exact same E.164 phone (`+201012345678`) entered immediately (`status = 'active'`, own `patients` profile, initial `consents` row, `HttpOnly`/`Secure`/`SameSite=Lax` cookie, `Cache-Control: no-store`) with zero cross-account visibility. Normalized duplicate email returned `409 conflict`. `PATCH /api/v1/me` enforced `If-Match` (`412 stale_revision`) and rejected role injection (`422`). |
| **Legacy compatibility (`FR-006`)** | Unresolved legacy `pending_review` account returned `403 pending_review` (bilingual Arabic/English) on correct password and `401` on wrong password (zero state leak). Approved legacy PBKDF2-SHA256 account signed in and transparently rehashed to `pbkdf2_sha256$310000$...`. Feature 003 uses additive `identity_login_throttles` so legacy `security_controls.login_throttles` coexists cleanly in shared schemas. |
| **US2 · 20 paired concurrent recovery trials (`FR-002`, `FR-005`, `SC-002`)** | All **20 / 20** paired concurrent reset confirmation races produced strictly `["expired", "ok"]` (at most 1 consumption under PostgreSQL `FOR UPDATE` row lock), identical neutral `202` replies for known vs unknown emails, and **0 / 40** successful reads on revoked devices across HTTP and a separate second PostgreSQL connection (`replica` engine). Unconfigured delivery provider failed closed (`503 unavailable`) with zero bypass. |
| **Password change & device revocation (`FR-004`, `FR-007`)** | `GET /api/v1/me/sessions` returned masked devices with zero raw tokens/digests; `DELETE /api/v1/me/sessions/{id}` returned indistinguishable `404` for missing and foreign sessions, `204` for own device with immediate second-replica invalidation; `POST /api/v1/me/password` rotated current session and revoked sibling devices. |
| **US3 · Privileged step-up & optional patient MFA (`FR-003`, `FR-004`)** | Password-only `staff` operator was denied `/api/v1/auth/elevated/verify` (`403 mfa_required`). Patient session with active verified optional patient MFA was also denied (`403 forbidden` — never substitutes). Cross-audience challenge verification failed (`403`). Enrolment verified TOTP before activation, rotated session on step-up (revoking pre-elevation cookie), expired stale MFA (>15 min), supported single-use recovery codes on factor loss (`410 expired` on replay), and wiped secret payloads on `DELETE /api/v1/me/factors/{id}` (`CHECK (revoked_at IS NULL OR secret_payload IS NULL)`). |
| **T09 & T15 synthetic isolation (`FR-007`)** | Mixed credentials (cookie + `Authorization: Bearer`) denied (`401`), untrusted `Origin` and bad CSRF denied (`403`), override headers (`X-User-Id`) denied (`422`), 5 failed logins locked account (`429 throttled` + `Retry-After` in Arabic), and revoked `audit_logs` `INSERT` privilege failed closed (`503 unavailable`) with zero profile disclosure. |
| **Migrations & rollback (`V`)** | Verified single linear head `002_secure_account_lifecycle`, clean `base → 001 → 002 → 001 → base → head` preserving legacy tables, forced RLS on all 13 tables, and zero routes mounted when `ACCOUNT_LIFECYCLE_ENABLED` is off. |

## Explicit synthetic boundaries (not claimed certified)

1. **Two independent authorised human reviewers (`T033` / `SC-003`)** — walkthrough prepared in [review.md](review.md) and left explicitly **OPEN** for actual human execution.
2. **Production D02 / D04 decisions, live SMS/email delivery providers, production load/performance tier testing, and cutover approval** — outside synthetic local acceptance.
3. **Staff invitations (`TEAM` family)** — owned by Feature 004 (`004-manage-workplace-grants`), excluded from this slice.
