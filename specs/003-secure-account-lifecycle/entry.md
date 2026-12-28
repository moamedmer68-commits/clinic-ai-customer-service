# Feature 003 local entry record

**2026-12-28** · Branch `feature/003-secure-account-lifecycle` · Isolated worktree `.worktrees/003`

The project owner authorised local synthetic development and testing for Feature 003 on top of the Feature 001 (`1665772`) workplace directory foundation, assuming responsibility for local synthetic fixtures, rollback rehearsal and development decisions. Programme-level D02/D04 approval, independent human review (SC-003 / T033) and any production cutover remain separate gates.

## Local synthetic entry baseline

| Area | Local entry decision |
| --- | --- |
| Predecessor baseline | Feature 001 (`1665772`, `001_workplace_directory`) with additive Alembic revision `002_secure_account_lifecycle` keeping a single linear migration head and default-off feature flag `ACCOUNT_LIFECYCLE_ENABLED`. |
| Identity mapping & invite boundary | Direct patient self-registration creates an immediately active `users` + `patients` subject without staff review and never merges accounts by phone or display name. Unresolved legacy `pending_review` accounts retain `legacy_review_status = 'pending_review'` and cannot bypass review. Approved legacy accounts with explicit mapping may rehash PBKDF2-SHA256 on first verified sign-in. Staff/workplace invitations belong to Feature 004 (`004-manage-workplace-grants`) and are excluded from this slice. |
| Audience & session separation (D02) | Separate `patient`, `staff` and `platform` audiences. Patient idle/absolute ceilings: 30 min / 12 h; privileged (`staff`/`platform`) idle/absolute ceilings: 15 min / 8 h. Sessions rotate on login and elevation, enforce `HttpOnly`/`Secure`/`SameSite=Lax` cookies with CSRF + `Origin` validation, reject mixed credentials (cookie + bearer or legacy bearer), and recheck `auth_version` + `revoked_at` live on every request across replicas. |
| Privacy & synthetic data (D04) | Synthetic fixtures only (`.example` / `.invalid` addresses, synthetic E.164 phones, offline delivery sink). Zero real credentials, patient records or reset secrets in logs, fixtures or Git. Missing delivery provider fails closed (`503`) with zero bypass and identical neutral recovery behavior. |
| Negative permission cases | Password-only privileged operator requesting elevated action (`403 mfa_required`), patient session (with or without patient MFA) requesting elevated action (`403`), cross-relative read on shared phone (`0` foreign rows), foreign session revocation (`404` indistinguishable from missing), expired/reused reset proof (`410`/`401`), stale `If-Match` revision (`412`), role-grant injection in `PATCH /me` (`422`), mixed credentials (`401`), missing CSRF/Origin (`403`), throttled login/reset (`429` + `Retry-After`), and audit outage (`503` fail-closed). |
| Bilingual errors | Localized `en-EG` and `ar-EG` messages via `Accept-Language` with `error.code`, `error.message`, `request_id`, `Cache-Control: no-store`, and `X-Request-ID`. |
| Rollback owner & stop rule | Project owner owns local disposable rollback (`alembic downgrade 001_workplace_directory` / disable `ACCOUNT_LIFECYCLE_ENABLED`). Incorrect legacy mapping stops cohort login, quarantines ambiguous links, preserves audit evidence and requires fresh authentication. |
| Independent acceptance | Two independent authorised human reviewers for SC-003 remain explicitly open in [review.md](review.md). |
