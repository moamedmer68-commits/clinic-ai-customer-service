# Independent reviewer walkthrough · 012 · Run a clinic shift

**Criteria** Plan entry evidence, SC-002 (T22) & SC-003 (T019) · **Branch** `feature/012-run-clinic-shift` · **Status** **OPEN — Awaiting actual human shift supervisor policy sign-off, staff usability trial, and independent reviewer execution**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate shift supervisor approval, usability timings, reviewer observations, or sign-offs. Entry evidence, SC-002, and SC-003 are satisfied only when real authorised human stakeholders and **two independent authorised human reviewers** (including a native Egyptian Arabic reviewer for `ar-EG` / `en-EG` copy, Cairo time, and EGP formatting) complete these checks using synthetic, redacted outputs and record their signed results below.

## Review boundary and privacy rules

- Inspect only synthetic verification outputs in [evidence.md](evidence.md), the reviewed contract [clinic-shift.openapi.yml](contracts/clinic-shift.openapi.yml), redacted `audit_logs` decision records, and synthetic screenshots under ignored `frontend/test-results/clinic-shift/`.
- Verify that zero cross-branch or cross-tenant patient records, foreign clinic details inside doctor busy intervals, duplicate cash receipts, or self-approved cash variances occur.

## Gate 1 — Shift supervisor status & cash policy entry approval (`plan.md`)

Confirm written shift supervisor approval of:
1. Attendance state machine (`confirmed → checked_in → in_service → completed`), 15-minute `no_show` grace window, and exceptional pre-service cancellation reason policy.
2. Cash drawer formula (`expected = captured cash − settled cash refunds − posted cash expenses`), unique collector references, zero-event receipt reprints, and independent fresh-MFA approval requirement for any non-zero close variance.

| Approver | Role | Policy scope reviewed | Date (UTC) | Decision |
| --- | --- | --- | --- | --- |
| Shift Supervisor (`TBD`) | `Pending` | Status machine, 15m grace window, cash drawer & variance approval | `Pending` | **OPEN** |

## Exercise 1 — Explain US1/US2 shift continuity & separation of duties

Review [evidence.md](evidence.md) for:
1. **Branch-scoped search & non-merging shared phone (`FR-001`, `FR-004`)**: Two people sharing `+201005551234` (call + walk-in) remain distinct records in Branch A1; patients in Branch A2 and Tenant B are invisible; racing two desks checking in one appointment yields strictly one positive queue number; revoking a desk's branch grant denies the very next search.
2. **Assigned-doctor care & separation of duties (`FR-002`, `FR-005`, `FR-006`)**: Receptionists are blocked (`403`/`409`) from starting/completing care or marking a checked-in/in-service/completed patient absent; doctors cannot create provisional patients (`403`) and see other-clinic bookings solely as opaque busy intervals (`busy_from`, `busy_until`).

Ask each reviewer to explain in their own words:
1. How CareDesk guarantees two arrivals sharing the same phone stay distinct and never receive duplicate queue numbers during simultaneous check-in.
2. Why a receptionist cannot complete a visit or mark a checked-in patient `no_show`, and what a multi-clinic doctor sees for another clinic's booking.

## Exercise 2 — Identify the safe response to Scenario 3 (US3 — duplicate cash submission & drawer discrepancy)

Review Scenario 3 verification outputs (`test_shift_cash_close.py`, `clinic-shift.spec.ts`, `evidence.md`):
1. **Single receipt on cash retry & zero-event reprint (`FR-003`, `FR-007`)**: Retrying `POST B/cash` with the same `Idempotency-Key` returns the exact same single receipt (`replayed=True`); reusing the key with different details fails `409`; `GET B/receipts/{id}` is strictly read-only.
2. **Bounded refunds & variance close (`FR-003`, `FR-008`)**: Over-refunds fail `409`; receptionist close fails `403`; `35,000` captured vs `34,500` physical count (`-500` variance) requires explanation (`422` if blank), transitions to `pending_approval`, blocks self-approval (`403`), requires fresh MFA (`<= 15 min`), and locks read-only after an independent approver signs off.
3. **Local rollback (`FR-008`)**: Unsetting `CLINIC_SHIFT_ENABLED` and rebuilding without `VITE_CLINIC_SHIFT_ENABLED=1` disables all 012 routes and omits `ClinicShift-*` chunks while preserving all committed visits, queue entries, invoices, payments, expenses, reconciliations, and audit logs.

Ask each reviewer to explain in their own words:
1. What happens when a collector retries a cash submission after an interruption and then reprints the receipt?
2. How does CareDesk prevent hiding a `−500` minor-unit (`−5.00 EGP`) drawer shortage or self-approving it?
3. What rollback action halts Feature 012 immediately if branch scope confusion occurs, without losing committed ledger or audit facts?

## Staff usability & keyboard timing trial (`SC-002` / `T22` — leave blank until actual human trial)

Target: 10 arrivals median check-in <= 20 s via keyboard & screen reader in `ar-EG` and `en-EG`, zero duplicate receipts, balanced close with 0 unexplained minor units.

| Language cohort | Participants | Median check-in (10 arrivals) | Duplicate receipts | Unexplained minor units | Trial date (UTC) | Status |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| `ar-EG` (Egyptian Arabic) | _Pending_ | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| `en-EG` (English Egypt) | _Pending_ | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |

## Independent reviewer sign-off record (`SC-003` — leave blank until actual human execution)

| Reviewer | Role / independence check | Locale verified | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
