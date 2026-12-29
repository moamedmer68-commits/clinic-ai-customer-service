# Independent reviewer walkthrough · 011 · Fulfil privacy rights

**Criteria** SC-003 & Human Bilingual Acceptance (`T017`, `T018`) · **Branch** `feature/011-fulfil-privacy-rights` · **Status** **OPEN — Awaiting actual human reviewer execution, bilingual usability review, and D02/D04/D05 governance approvals**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate reviewer participation, bilingual usability findings, or sign-offs. `T017` and `T018` (`SC-003`) are satisfied only when real participants and **two independent authorised human reviewers** (including a native Egyptian Arabic reviewer for `ar-EG` / `en-EG` copy and Cairo date/time formatting) complete these exercises using redacted, synthetic outputs and record their signed results below.

## Review boundary and privacy rules

- Inspect only synthetic verification outputs in [evidence.md](evidence.md), the reviewed contract [privacy-rights.openapi.yml](contracts/privacy-rights.openapi.yml), PII-free `AUD` privacy audit entries (`GET /api/v1/admin/privacy/audit`), and synthetic screenshots under ignored `frontend/test-results/privacy/`.
- Verify that zero foreign tenant data, zero raw credentials/secrets, zero internal notes, and zero previously erased archives, attachments, or retrieval index entries reappear across export, correction, erasure, or backup-restore replay flows.

## Exercise 1 — Explain atomic single-use export, attributable correction, and consent separation (US1 / US2)

Review the synthetic verification outputs in [evidence.md](evidence.md) for:
1. **Atomic one-time export (`FR-001`, `FR-005`, `FR-006`)**: Two concurrent `GET /api/v1/files/{id}` requests race against `UPDATE privacy_requests SET download_consumed_at = ... WHERE download_consumed_at IS NULL AND download_expires_at > clock_timestamp()`. Exactly one succeeds (`200`) with only the requester's permitted data (excluding foreign users, internal notes, and security evidence); the second fails (`410`); a third attempt after withdrawal or 24h expiry fails (`410`); reissuing requires fresh step-up verification (`mfa_required` if stale); `audit_logs` contains zero archive content.
2. **Separated consents & attributable correction (`FR-002`, `FR-004`)**: `GET/POST /api/v1/me/consents` separates required core purposes from optional purposes (`reminders`, `clinic_updates`, `feedback`) in both `ar-EG` and `en-EG`. Correcting a disputed phone number or display name via `POST /api/v1/me/contact-correction` attributes the change to the actor without re-enabling withdrawn optional purposes; downstream reminder send checks honor withdrawal.

Ask each reviewer to explain in their own words:
1. Why does CareDesk bind export archive access to an atomic single-use database claim with a `<= 24h` window rather than a reusable signed link?
2. How does the system guarantee that correcting a disputed contact never silently re-enables withdrawn optional reminder sends?

## Exercise 2 — Identify the safe response to Scenario 3: erasure with active visit, partial legal hold, backup restore and hold release (US3 / T17 / SC-003)

Review the Scenario 3 verification outputs (`test_erasure_holds_restore.py`, `privacy-rights.spec.ts`, and [evidence.md](evidence.md)):
1. **Designated reviewer + fresh MFA + hold precedence (`FR-003`, `FR-007`, `FR-008`)**: Only `platform_super_admin` (`audience = 'platform'`) with fresh MFA (`<= 15 min`) and explicit reason can authorize erasure. Credentials, sessions, auth factors, unconfirmed holds, pending outbox sends, and optional consents are revoked immediately. Active confirmed visits remain intact so **care continues through clinic staff**.
2. **Scoped legal hold & 7-path erasure ledger (`FR-003`, `FR-007`)**: A scoped legal hold on an invoice (`TAX-EG-2026-001`, mandatory future `review_at`) restricts ONLY that invoice, records per-copy status across all 7 paths (`live_db`, `replicas`, `search_indexes`, `delivery_queues`, `files`, `exports`, `backup_restore`) with owner and next review date, and NEVER reactivates credentials, reminders, or staff search browsing.
3. **Backup restore & tombstone replay (`T17`, `SC-001`, `SC-002`)**: After restoring a pre-deletion snapshot, `POST /api/v1/admin/privacy/tombstones/replay` re-enforces durable `privacy_tombstones` so the old export archive, old attachment, search index entry, and retrieval entry remain denied, while the held invoice stays restricted and explained.
4. **Hold release & policy re-evaluation**: Releasing the hold with a recorded reason clears the hold restriction on the invoice and updates affected ledger rows, while permanently keeping tombstoned items denied.
5. **D04 provisional governance & rollback**: Automated production expiry schedules stay blocked until Risk Register decision `D04` approves each class; unsetting `PRIVACY_RIGHTS_ENABLED` and rebuilding without `VITE_PRIVACY_RIGHTS_ENABLED=1` disables Feature 011 cleanly while preserving all committed privacy evidence and legacy export/delete rights.

Ask each reviewer to explain in their own words:
1. When a patient with an active confirmed visit and a tax hold on an invoice requests erasure, what is revoked immediately, how does care continue safely, and what happens to the held invoice?
2. After a pre-deletion backup is restored, how does CareDesk ensure zero erased archives, attachments, or retrieval index entries become accessible again?
3. What happens when the legal hold is later released, and what governance decision (`D04`) must be recorded before real production retention purges run?

## Bilingual human usability & governance acceptance record (`T017` — leave blank until actual human review)

| Cohort / Gate | Participants / Authority | Outcome | Date (UTC) | Status |
| --- | --- | --- | --- | --- |
| `ar-EG` (native Egyptian Arabic P12/A13 clarity) | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| `en-EG` (English Egypt P12/A13 clarity) | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| Programme Risk Register `D02`, `D04`, `D05` approvals | _Pending Owner / Privacy Counsel_ | _Pending_ | _Pending_ | **OPEN** |

## Independent reviewer sign-off record (`T018` / `SC-003` — leave blank until actual human execution)

| Reviewer | Role / independence check | Locale verified | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/erased data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
