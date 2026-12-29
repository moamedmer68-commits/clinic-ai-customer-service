# Independent reviewer walkthrough · 010 · Manage patient visits

**Criteria** SC-002 & SC-003 (T017) · **Branch** `feature/010-manage-patient-visits` · **Status** **OPEN — Awaiting actual human reviewer execution and bilingual usability study**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate reviewer participation, usability study timings, observations or sign-off. SC-002 and SC-003 are satisfied only when real participants and **two independent authorised human reviewers** (including a native Egyptian Arabic reviewer for `ar-EG` / `en-EG` copy, Cairo date/time and EGP formatting) complete these exercises using redacted, synthetic outputs and record their signed results below.

## Review boundary and privacy rules

- Inspect only synthetic verification outputs in [evidence.md](evidence.md), the reviewed contract [patient-visits.openapi.yml](contracts/patient-visits.openapi.yml), redacted `audit_logs` decision records and classified synthetic screenshots under ignored `frontend/test-results/patient-portal/`.
- Verify that zero foreign patient history, provisional walk-in records, foreign ticket references, raw credentials, arbitrary open redirects or previous-account drafts appear across sign-in, review, dashboard or support flows.

## Exercise 1 — Explain guest-to-auth live-terms review, timeout recovery and AI-offline support (US1 / US2)

Review the synthetic verification outputs in [evidence.md](evidence.md) for:
1. **Guest selection across validated auth return (`FR-001`, `FR-005`, `T13`)**: Guest picks a public time on B01 (`/book/:offering`), signs in or registers on I01 (`/me/sign-in`) across a strictly validated same-origin return path (`validateReturnPath` rejects external origins), and returns to B02 (`/book/review`) without re-entering clinic/branch/service/time. Live fee and policy are re-fetched for the authenticated patient; switching locale or encountering a fee/policy change announces BOTH old and new values, resets agreement, and returns focus to the changed-terms alert before confirmation. Confirmed bookings render a printable B03 receipt (`/visits/:id/receipt`) showing `Africa/Cairo` local time, EGP fee and booking reference without reposting on refresh.
2. **Timeout reconciliation & verified self visits (`FR-002`, `FR-004`, `T06`)**: If confirmation times out, the pending `Idempotency-Key` stays bound to the active `user_id` without auto-retrying. Reopening P01 (`/me`) or P02 (`/me/visits`) reconciles a committed visit into a single confirmed reference or keeps an unresolved write clearly pending with safe X30 lookup and direct P13 support. `GET /api/v1/me/appointments` joins exclusively to the user's active self `patients` record (`patients.user_id = actor AND status = 'active'`), excluding provisional walk-in records and preserving immutable past visit fees.
3. **Profile (`P03`) and direct AI-offline support (`P13`, `FR-004`, `FR-006`, `T10`, `T22`)**: Patients edit permitted profile fields via `GET/PATCH /api/v1/me` with `If-Match` optimistic locking (read-only verified email with fresh-challenge notice). Direct support (`/me/help`, `/api/v1/tickets`) operates completely without AI (`GEMINI_API_KEY` absent / graph unavailable), preserves safe drafts on network errors, never auto-shares assistant transcripts, and clearly separates automatic system acknowledgment from human support replies.

Ask each reviewer to explain in their own words:
1. Why must guest selections re-fetch live price and policy terms after sign-in, and what happens visually and for keyboard focus when the fee changes before acceptance?
2. How does CareDesk prevent duplicate bookings when a confirmation times out and the patient reopens their upcoming visits?
3. How does P13 customer support remain usable during an AI outage while clearly distinguishing automatic acknowledgment from a human response?

## Exercise 2 — Identify the safe response to Scenario 3 (US3 — account switch during review & foreign detail link)

Review the Scenario 3 verification outputs (`test_patient_visits.py`, `test_support_tickets.py`, `patient-visits.spec.ts` & `evidence.md`):
1. **Immediate client state wipe on subject change (`FR-003`, `FR-007`)**: Switching from Patient A to Patient B (or signing out / restoring from bfcache) immediately clears Patient A's `sessionStorage` guest selection, pending `Idempotency-Key` record, CSRF token and cached visit details.
2. **Indistinguishable server denial (`FR-003`, `FR-007`)**: When Patient B opens Patient A's `/visits/{id}` detail link, `GET /api/v1/visits/{id}` returns `404` with zero Patient A details; `GET /api/v1/me/appointments` returns zero Patient A rows; replaying Patient A's opaque cursor fails `422`; attaching Patient A's visit to a support ticket fails `404`; and staff accounts receive `403` on patient-only `/me/appointments` and `/tickets`.
3. **Safe recovery UI (`FR-003`)**: Opening a foreign `/visits/{id}` link displays zero foreign history and directs the newly signed-in patient to view their own visits or start a fresh visit selection.
4. **Local rollback (`FR-007`)**: Unsetting `PATIENT_PORTAL_ENABLED` and rebuilding frontend without `VITE_PATIENT_PORTAL_ENABLED=1` disables `/api/v1/me/appointments` & `/api/v1/tickets` (`404`) and excludes the lazy `PatientPortal-*` bundle while preserving all committed appointments, tickets, replies and audit logs.

Ask each reviewer to explain in their own words:
1. What happens when Patient B signs in on the same browser after Patient A was reviewing a visit, and opens Patient A's `/visits/{id}` link?
2. Why can neither a provisional walk-in record with the same display name nor a copied opaque pagination cursor expose another person's visit history?
3. What rollback control disables Feature 010 immediately without losing committed visit or support records?

## Bilingual unaided usability study record (`SC-002` — leave blank until actual human study)

Target: ≥9 of 10 participants per language (`ar-EG` and `en-EG`) complete booking unaided within 3 minutes, ≥90% move and cancel unaided, and 0 participants see foreign history.

| Language cohort | Participants | Unaided book <= 3 min | Unaided move & cancel | Foreign history seen | Study date (UTC) | Status |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `ar-EG` (Egyptian Arabic) | _Pending_ | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| `en-EG` (English Egypt) | _Pending_ | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |

## Reviewer sign-off record (`SC-003` — leave blank until actual human execution)

| Reviewer | Role / independence check | Locale verified | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
