# Independent reviewer walkthrough · 009 · Reserve, move and cancel visits

**Criterion** SC-003 (T020) · **Branch** `feature/009-reserve-and-move-visits` · **Status** **OPEN — Awaiting actual human reviewer execution**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate reviewer participation, observations or sign-off. SC-003 is satisfied only when **two independent authorised human reviewers** (including a native Egyptian Arabic reviewer for `ar-EG` / `en-EG` copy, Cairo times and EGP formatting) complete this walkthrough using redacted, synthetic outputs and record their signed results below.

## Review boundary and privacy rules

- Inspect only synthetic verification outputs in [evidence.md](evidence.md), the reviewed contract [booking-authority.openapi.yml](contracts/booking-authority.openapi.yml), redacted `audit_logs` decision records and classified synthetic screenshots under ignored `frontend/test-results/booking/`.
- Verify that zero foreign patient names/phones, foreign clinic or doctor details, raw idempotency keys or private visit references belonging to another actor appear in responses, logs or UI states.

## Exercise 1 — Explain single-authority booking, lost-response X30 recovery and atomic moves (US1 / US2)

Review the synthetic verification outputs in [evidence.md](evidence.md) for:
1. **Single authority & 100-claim concurrency (`FR-001`, `FR-004`, `FR-005`, `SC-001`, `SC-002`, `T03`)**: Online, phone, walk-in and assisted channels commit through one PostgreSQL 16 transaction domain with forced RLS, unique blocking slot constraint and global doctor GiST exclusion across clinics. In 100 concurrent claims on one slot, exactly 1 contender wins (`201`) and 99 receive generic `409` without leaking the winner's identity or foreign clinic.
2. **Idempotent replay & X30 lookup (`FR-001`, `FR-008`, `T06`, `X30`)**: Replaying the same `Idempotency-Key` with the identical normalized request returns the same committed receipt without creating a second booking; reusing the key with a changed payload fails `409`. Calling `POST /api/v1/operations/lookup` recovers the committed receipt after a lost response only for the original authorised actor; an unrelated actor receives indistinguishable `404`.
3. **Atomic move & 100 mid-transaction failures (`FR-002`, `FR-006`, `SC-001`, `SC-002`, `T07`)**: Moving a confirmed visit locks original and target, restricts moves to the same clinic, branch, doctor and service on a distinct slot, retires the original to `rescheduled` and inserts one `previous_id`-linked successor atomically. Across 100 injected mid-move failures and competing target claims, 0 originals are lost — original status (`confirmed`), price, version and history stay untouched with 0 orphan successors.
4. **AI-offline independence & latency (`SC-001`, `SC-002`, `T10`)**: With provider credentials removed/unreachable, core booking/move/cancel commands continue operating directly through the booking authority within the `p95 <= 750 ms` and `p99 <= 1500 ms` targets.

Ask each reviewer to explain in their own words:
1. Why can neither a patient double-clicking nor 100 simultaneous online/desk contenders create two bookings for the same doctor time?
2. How does a patient who loses the network response recover their confirmed reference safely without risking a duplicate booking or letting another user look up their visit?
3. What guarantees that a failed move partway through the database transaction leaves the original visit confirmed at its original price and history?

## Exercise 2 — Identify the safe response to Scenario 3 (US3 — expired holds, revoked grants & changed terms)

Review the Scenario 3 verification outputs (`test_holds_and_cancellations.py`, `booking-authority.spec.ts` & `evidence.md`):
1. **Bounded holds & expiry (`FR-003`, `T05`)**: Holds expire at the earlier of 5 minutes or slot start (`LEAST(clock_timestamp() + interval '5 minutes', starts_at)`). Attempting to confirm at or after `hold_expires_at` transitions the hold to `expired` with append-only history/outbox, returns `410 expired` with fresh `current_terms`, and never confirms a stale hold. Stale foreign holds are expired cleanly before capacity checks; if cleanup is blocked, booking fails closed (`503`) without double-booking.
2. **Authority re-check under lock (`FR-008`, `T05`)**: Revoking a staff member's workplace grant denies subsequent mutations (`404` indistinguishable scope denial) even on previously held or known appointments.
3. **Changed price or cancellation policy (`FR-003`, `FR-006`, `FR-007`)**: Changing the published fee or clinic `policy_version` before confirmation or cancellation rejects the stale choice (`409 terms_changed`), returns fresh `current_terms`, and requires deliberate review and fresh confirmation (with safe `Keep visit` initial focus inside the cancellation dialog).
4. **Local rollback (`FR-008`)**: Unsetting `BOOKING_AUTHORITY_ENABLED` and rebuilding frontend without `VITE_BOOKING_AUTHORITY_ENABLED=1` immediately disables routes and excludes the lazy `Booking-*` bundle while preserving all committed appointments, history, receipts and audit logs.

Ask each reviewer to explain in their own words:
1. What happens when a patient clicks confirm right at or after their 5-minute hold expires, and why must they review fresh terms before booking again?
2. How does the system protect a patient when clinic fees or cancellation terms change between viewing a slot/visit and clicking confirm or cancel?
3. How do the `ar-EG` (RTL 320 px) and `en-EG` (LTR 768 px / 1280 px) screens keep private details within the authorised audience and prevent accidental confirmation or cancellation?

## Reviewer sign-off record (leave blank until actual human execution)

| Reviewer | Role / independence check | Locale verified | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
