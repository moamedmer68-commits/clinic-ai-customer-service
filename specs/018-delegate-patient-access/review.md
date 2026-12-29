# Independent reviewer walkthrough & release gates · 018 · Delegate patient access

**Criteria** Plan entry evidence, `D02`/`D03`/`D04`, `PAT-03`, `X18`, Feature 024 activation gate, `SC-003` · **Branch** `feature/018-delegate-patient-access` · **Status** **OPEN — Awaiting legal/product D02/D03/D04 approvals, native Egyptian Arabic review, Feature 024 activation gate, and two independent human reviewer walkthroughs**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate legal, privacy, product, native Egyptian Arabic, or independent reviewer sign-offs. Release readiness is satisfied only when real authorised stakeholders and **two independent authorised human reviewers** complete these checks and record signed outcomes below.

## Gate 1 — Risk Register `D02` / `D03` / `D04` & Activation Gate `024`

- Legal & product eligibility rules for parent/guardian, caregiver, family member, and power-of-attorney delegations (`D02`).
- Privacy notice, consent boundary, and evidence access/download controls (`D03`).
- Approved evidence document classes, entitled reviewer roles, and retention/purge schedules for delegation evidence and tombstones (`D04`).
- Feature 024 release-readiness / cohort activation gate (note: P05 Favorites can ship independently after pilot under `PATIENT_FAVORITES_ENABLED`).

| Gate | Owner / Role | Scope | Date (UTC) | Decision |
| --- | --- | --- | --- | --- |
| `D02` Legal & Product Eligibility | Legal / Product (`TBD`) | Eligible relationships, minor/guardian/adult rules, maximum grant duration | `Pending` | **OPEN** |
| `D03` Privacy & Audience Boundary | Legal / Privacy (`TBD`) | Evidence handling, non-inheritance of messages/exports/payments, revocation notice | `Pending` | **OPEN** |
| `D04` Evidence & Retention | Privacy / Operations (`TBD`) | Evidence classes, reviewer authority, retention & erasure rules | `Pending` | **OPEN** |
| Feature 024 Gate | Programme Owner (`TBD`) | Production activation & cohort rollout approval | `Pending` | **OPEN** |

## Gate 2 — Native Egyptian Arabic Copy & Bilingual Usability Review

- Native Egyptian Arabic review of `P04 Family access`, `P05 Favorites`, Acting-as / Booking-for banners, pending/revoked/expired notices, and error responses (`frontend/src/features/delegation/messages.ts` & `clinic_platform/delegation/routes.py`).

| Review | Owner | Date (UTC) | Findings | Status |
| --- | --- | --- | --- | --- |
| Native Egyptian Arabic review (`ar-EG`) | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| Bilingual keyboard & screen-reader walkthrough | _Pending_ | _Pending_ | _Pending_ | **OPEN** |

## Gate 3 — Two Independent Human Reviewer Walkthroughs (`SC-003`)

Review [evidence.md](evidence.md), [contracts/interface.md](contracts/interface.md), [contracts/delegated-access.openapi.yml](contracts/delegated-access.openapi.yml), and synthetic screenshots under ignored `frontend/test-results/delegation/`. Each reviewer must independently:
1. Explain the successful outcome for US1 (removing a saved doctor leaves visits and other patients untouched) and US2 (verified delegate selects beneficiary with visible acting user, beneficiary name, and permitted actions through confirmation).
2. Identify the safe response to Scenario 3 (US3 — grant withdrawn while review is open) without exposing another person's information, confirming zero post-withdrawal reads or changes across 20 concurrent revocation races and zero favorites visibility to delegates.

| Reviewer | Role / independence check | Locale verified | Date (UTC) | US1/US2 explanation | Scenario 3 safe response | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
