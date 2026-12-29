# Independent reviewer walkthrough & release gates · 016 · Reconcile clinic payments

**Criteria** Plan entry evidence, `D03`/`D04`/`D05`/`D07`, `X20`/`X21`/`X22`, Feature 024 activation gate, `SC-003` (`T017`) · **Branch** `feature/016-reconcile-clinic-payments` · **Status** **OPEN — Awaiting human D07 merchant/accounting/tax/refund approvals, provider sandbox agreement, native Egyptian Arabic review, staffed settlement rehearsal, Feature 024 gate, and two independent reviewer walkthroughs**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate merchant approvals, accountant sign-offs, provider sandbox credentials, Egyptian Arabic ratings, rehearsal outcomes, or reviewer approvals. Release readiness is satisfied only when real authorised stakeholders and **two independent authorised human reviewers** complete these checks and record signed outcomes below.

## Gate 1 — Risk Register `D03` / `D04` / `D05` / `D07` & Entry Evidence

- Signed merchant/payment processor agreement and approved hosted-checkout provider SDK (`D07`, `X20`).
- Accountant-approved EGP journal, tax, deposit, cancellation, and refund rules (`D07`, `X21`, `X22`).
- Retention, privacy, and residency boundaries for financial ledger and audit records (`D03`/`D04`/`D05`).
- Feature 024 release-readiness / cohort activation gate.

| Gate | Owner / Role | Scope | Date (UTC) | Decision |
| --- | --- | --- | --- | --- |
| `D03`/`D04`/`D05` | Legal / Privacy (`TBD`) | Financial ledger & audit retention, privacy, residency | `Pending` | **OPEN** |
| `D07` Merchant & Provider | Finance & Engineering (`TBD`) | Signed provider agreement, live webhook secret custody, hosted checkout allowlist | `Pending` | **OPEN** |
| `D07` Accounting & Tax | Accountant (`TBD`) | Deposit %, cancellation/refund policy, invoice/adjustment journal & tax rules | `Pending` | **OPEN** |
| Feature 024 Gate | Programme Owner (`TBD`) | Production activation & cohort rollout approval | `Pending` | **OPEN** |

## Gate 2 — Native Egyptian Arabic Copy & Staffed Settlement Rehearsal

- Native Egyptian Arabic review of `P14`, `P15`, sandbox checkout, `F01`/`F02`/`F03`, and `A06` wording, deposit/refund terms, and error messages (`frontend/src/features/finance/messages.ts` & `clinic_platform/billing/routes.py`).
- Staffed clinic finance rehearsal covering late capture after hold expiry, amount-mismatch checkout pause, independent fresh-MFA partial refund approval, and daily EGP close beside Feature 012 cash drawer & expenses.

| Rehearsal / Review | Owner / Branch | Date (UTC) | Findings | Status |
| --- | --- | --- | --- | --- |
| Native Egyptian Arabic review | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| Staffed settlement & refund rehearsal | _Pending_ | _Pending_ | _Pending_ | **OPEN** |

## Gate 3 — Two Independent Human Reviewer Walkthroughs (`SC-003`)

Review [evidence.md](evidence.md), [contracts/interface.md](contracts/interface.md), and synthetic screenshots under ignored `frontend/test-results/sandbox-finance/`. Each reviewer must independently explain:
1. How US1 keeps browser returns pending until verified capture and explicit Feature 009 booking confirmation agree, and how US2 records late captures after hold expiry for staffed review without reopening lost slot capacity or creating duplicate credits across 100 duplicated/reordered events.
2. How Scenario 3 (`US3`) locks the captured balance (`settled + reserved <= captured`, refusing `5,001` when `10,000 - 3,000 - 2,000 = 5,000` remains), enforces independent fresh-MFA approval (denying self-approval and stale MFA), preserves original receipt traceability, and exposes zero foreign patient or payment data.

| Reviewer | Role / independence check | Locale verified | Date (UTC) | US1/US2 explanation | Scenario 3 safe response | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
