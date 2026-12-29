# Independent reviewer walkthrough · 013 · Govern support cases

**Criteria** Plan entry evidence, D02/D04/D05 gates & SC-003 (T019) · **Branch** `feature/013-govern-support-cases` · **Status** **OPEN — Awaiting actual human shift supervisor policy sign-off, bilingual staff usability review, and independent reviewer execution**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate shift supervisor approval, Risk Register decisions, usability observations, or reviewer sign-offs. Entry evidence and SC-003 are satisfied only when real authorised human stakeholders and **two independent authorised human reviewers** (including a native Egyptian Arabic reviewer for `ar-EG` / `en-EG` copy, fallback contact phrasing, and Cairo time formatting) complete these checks using synthetic, redacted outputs and record their signed results below.

## Review boundary and privacy rules

- Inspect only synthetic verification outputs in [evidence.md](evidence.md), the reviewed contract [support-governance.openapi.yml](contracts/support-governance.openapi.yml), redacted `audit_logs` decision records, and synthetic screenshots under ignored `frontend/test-results/support-governance/`.
- Verify that zero foreign tenant cases, zero leaked internal staff notes in patient views, zero false patient-contact claims, zero raw chat transcripts, and zero unmasked patient details after grant revocation/closure occur.

## Gate 1 — Shift supervisor status/routing policy & Risk Register decisions (`plan.md`)

Confirm written approval of:
1. Case lifecycle (`pending -> acknowledged -> resolved` or `cancelled`), urgent (15 staffed minutes) vs routine (1 working day) SLA targets, overdue shift-manager escalation, and direct fallback contact copy (`D05`).
2. Risk Register decisions `D02`, `D04`, and `D05` applicable to Feature 013 support retention, public fallback contacts, and staffing ownership.

| Approver | Role | Policy scope reviewed | Date (UTC) | Decision |
| --- | --- | --- | --- | --- |
| Shift Supervisor (`TBD`) | `Pending` | Case status, SLA escalation, fallback contacts (`D05`) | `Pending` | **OPEN** |
| Programme Owner (`TBD`) | `Pending` | Risk Register `D02`, `D04`, `D05` | `Pending` | **OPEN** |

## Exercise 1 — Explain US1/US2 durable intake, delivery-failure transparency & audience separation

Review [evidence.md](evidence.md) for:
1. **Offline-assistant intake & `503` fallback (`FR-001`, `FR-005`, `FR-006`)**: Every one of 20 cases has a durable `HD-...` reference, named owner, and due time without claiming patient contact; disabled delivery keeps the case saved (`delivery_status = 'failed'`); missing fallback owner or DB write failure returns `503` with approved bilingual direct contact and zero fake ticket ID.
2. **Overdue escalation & gap-free patient replies (`FR-002`, `FR-006`)**: Overdue cases escalate across closed shifts to the named shift manager; reassignment preserves staff history; private internal notes (`audience = 'internal'`) stay invisible to patients and never create gaps in patient `visible_sequence` (`1, 2, ...`) on either Feature 013 or Feature 010 endpoints.

Ask each reviewer to explain in their own words:
1. How CareDesk prevents both lost urgent complaints during worker outages and false "patient contacted" claims.
2. How CareDesk ensures patients never see internal staff notes or observe missing reply numbers between visible replies.

## Exercise 2 — Identify the safe response to Scenario 3 (US3 — temporary support grant revocation & masking)

Review Scenario 3 verification outputs (`test_grants_oversight.py`, `support-governance.spec.ts`, `evidence.md`):
1. **Independent MFA approval & metadata-only boundary (`FR-003`, `FR-007`)**: Platform support starts strictly masked; platform-only complaints stay metadata-only (`409`); temporary field-level grants require clinic scope, explicit verbs/fields, reason, TTL <= 30 min (`422` if >30), fresh MFA (`403` if stale), and an independent approver (`403` on self-approval).
2. **Immediate revocation & masking (`FR-003`, `FR-008`)**: Revoking the grant, reassigning the case, or closing the case revokes active grants atomically so the very next `GET /api/v1/support/cases/{id}` is masked and `GET /api/v1/admin/audit` is denied (`403`). Revoked clinic staff are denied immediately on old `R07` notices (`T09`), and opted-out/cancelled reminders are suppressed (`T12`).
3. **Local rollback (`FR-008`)**: Unsetting `SUPPORT_GOVERNANCE_ENABLED` and rebuilding without `VITE_SUPPORT_GOVERNANCE_ENABLED=1` disables all 013 routes and omits `SupportGovernance-*` chunks while preserving all committed cases, replies, grants, notifications, routing configs, feature flags, and audit logs.

Ask each reviewer to explain in their own words:
1. What happens on the very next read after a support case is closed, reassigned, or its temporary grant is revoked?
2. Why can a platform support operator neither self-approve a grant nor obtain field-level clinic data on a platform-only ticket?
3. What rollback step halts Feature 013 immediately without erasing committed case or audit records?

## Bilingual staff usability & Egyptian Arabic review (`T019` — leave blank until actual human review)

| Language cohort | Participants | Status/delivery distinction clear? | Internal vs patient note distinction clear? | Review date (UTC) | Status |
| --- | ---: | --- | --- | --- | --- |
| `ar-EG` (native Egyptian Arabic) | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| `en-EG` (English Egypt) | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |

## Independent reviewer sign-off record (`SC-003` — leave blank until actual human execution)

| Reviewer | Role / independence check | Locale verified | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
