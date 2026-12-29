# Feature 009 isolated development entry

**Date:** 2026-12-29 · **Branch:** `feature/009-reserve-and-move-visits` · **Base:** `main` @ `a12de51` (integrated Features 001–008 + Governance 0.3.0 + T025).

The owner authorized continuing isolated, default-off local development on `feature/009-reserve-and-move-visits` under the [CareDesk Constitution 0.3.0](../../.specify/memory/constitution.md) workflow. Production policy sign-offs (`D03`, `D04`, `D05`), independent human walkthroughs (`SC-003`), live payment/deposit settlement (`016`), attendance (`012`), and rollout authorization remain separate open gates.

| Area | Authorized local development boundary |
| --- | --- |
| Single booking authority | One PostgreSQL 16 transaction domain (`appointments`, `appointment_history`, `idempotency_keys`, `outbox_events`, `audit_logs`, `clinic_patients`) shared by `online`, `phone`, `walk_in`, and `assisted` channels with global doctor GiST exclusion and advisory lock namespace `805`. |
| Hold lifetime & expiry | Optional capacity holds expire at `LEAST(clock_timestamp() + interval '5 minutes', starts_at)`. Expired holds transition to `expired` with history and outbox before capacity checks and never confirm (`410 expired` with fresh terms). |
| Atomic move (pilot scope) | Same clinic, same branch, same doctor, same service, distinct target slot (`target_slot_id <> original.slot_id`). Marks original `rescheduled` and inserts one `previous_id` successor atomically; any failure rolls back both changes. |
| Cancellation policy | Free cancellation for unpaid visits before `starts_at` when `expected_policy_version` matches current clinic `policy_version`. Changed policy returns `409 conflict` with current policy for fresh review. |
| Replay & X30 lookup | Scoped `idempotency_keys` (`>= 48h` retention, meeting `>= 24h` contract) bound to `(clinic_id, actor_id, operation, key_digest)` and normalized `request_digest`. Re-authorizes caller on replay and `POST /api/v1/operations/lookup`; lookup never works by public reference alone. |
| Local rollback | Unset `BOOKING_AUTHORITY_ENABLED` and rebuild frontend without `VITE_BOOKING_AUTHORITY_ENABLED=1`. Preserve committed appointments, history, idempotency receipts, audit logs, and outbox rows. `007_reserve_and_move_visits` downgrade is strictly guarded and only permitted on empty disposable synthetic tables. |
