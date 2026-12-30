# Controlled Pilot Validation Runbook (Feature 024 · PIL-01)

This runbook governs staged synthetic and consented pilot cohort evaluation. It introduces **no public API**, **no automatic expansion**, and **no launch approval**. Every progression (`1 -> 3 -> 10` clinics) requires a separate signed owner decision.

## 1. Entry Prerequisites (Must All Be Verified Before Exposure)

1. Feature `023` release and recovery rehearsal passes for the exact candidate revision (`40`-character Git SHA) with a retained previous compatible revision.
2. Named accountable owners are recorded: **Pilot Owner**, **Privacy Lead**, and **On-Call Rollback Lead**.
3. Written legal, clinic, and staffing clearance is attached (D01, D03, D04, D05, D07, D08).
4. Optional AI assistance remains **OFF** (`AI_RECEPTIONIST_ENABLED` unset/false); clinic payments use **cash at the clinic** (`manual_cash = true`).
5. Pre-exposure cohort rehearsal passes on two branches plus a doctor shared with a separate synthetic practice: manual `ar-EG` and `en-EG` booking, cash collection, staff support intake, strict branch/clinic isolation, and rollback drill.

## 2. Scorecard Evaluation Command

Evaluate a synthetic or reconciled cohort manifest and write a new gitignored evidence report:

```powershell
python -m deployment.pilot_scorecard `
  --wave .pytest-tmp-pilot-wave.json `
  --evidence .pytest-tmp-pilot-evidence.json
```

### Mandatory Gates (`T25` / `SC-002`)

- **Duration & volume (independent):** at least **7 consecutive stable days** AND at least **50 distinct confirmed visits** (`6 days / 60` and `7 days / 49` both return `hold`).
- **Distinct denominators:** publish `raw_completion`, `eligible_completion` (>= 70% target), `lost_slot_rate`, `assisted_completed`, and `interrupted` separately.
- **Per-language readiness:** >= 90% unaided completion in both `ar-EG` and `en-EG`, suppressing any cohort/locale with fewer than 5 starts.
- **Cohort caps:** advance strictly `1 -> 3 -> 10` clinics; `owner_signoff` remains `OPEN` and `approval_to_expand` remains `false` in all automated outputs.

## 3. Incident Freeze & Rollback Procedure (User Story 3)

On any suspected isolation breach, double-booked/overlapping visit, or false/duplicate receipt:

1. **Freeze new exposure immediately** (`status = "stop"`, `freeze_new_exposure = true`, disable cohort onboarding flags).
2. **Protect existing visits** — never cancel or discard confirmed patient receipts; maintain a staffed manual contact path.
3. **Preserve evidence & reconcile** — page Operations and Privacy leads within 10 minutes (target containment <= 30 minutes), reconcile every receipt and audit trail, and restore the `retained_revision` if needed.
4. **No automatic reopen** — reopening requires completed reconciliation and fresh written owner acceptance.
