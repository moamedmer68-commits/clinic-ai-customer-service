# Independent reviewer walkthrough · 006 · Verify the clinic directory

**Criterion** SC-004 (T017) · **Branch** `feature/006-verify-clinic-directory` · **Status** **OPEN — Awaiting actual human reviewer execution**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate reviewer participation, observations or sign-off. SC-004 is satisfied only when **two independent authorised human reviewers** (including a native Arabic reviewer for `ar-EG` / `en-EG` copy and formatting) complete this walkthrough using redacted, synthetic outputs and record their signed results below.

## Review boundary and privacy rules

- Inspect only synthetic verification outputs in [evidence.md](evidence.md), the frozen contract [clinic-directory.openapi.yml](contracts/clinic-directory.openapi.yml), redacted `audit_logs` decision records and classified synthetic screenshots under ignored `frontend/test-results/clinic-directory/`.
- Verify that zero raw licence numbers/digests, private evidence `file_id`s, unapproved sibling branches, pending namesake doctors or foreign clinic records appear in public previews or logs.

## Exercise 1 — Explain independent approval, namesake distinction, scoped edits and X31 quarantine (US1 / US2)

Review the synthetic verification outputs in [evidence.md](evidence.md) for:
1. **Draft isolation & independent review (`FR-001`, `FR-004`, `FR-006`, `T21`)**: Applicant submits a two-branch clinic and quarantined evidence. Draft/declined applications confer zero workplace role. Self-review, practice-affiliated admin review, non-platform callers, stale MFA (>15 min) and stale `If-Match` revisions are denied. Approving Branch 1 publishes ONLY Branch 1; editing Branch 1 clears `approved_revision` and unpublishes until re-reviewed; Branch 2 never inherits Branch 1's evidence.
2. **Same-name professional distinction (`SC-001`, `T01`)**: Two doctors sharing identical Arabic/English names (`د. سارة منصور` / `Dr. Sara Mansour`) hold distinct `doctors.id` UUIDs; approving only Doctor 1 excludes Doctor 2; source credential files never appear in public preview.
3. **Multi-practice edits, immutable EGP pricing & X31 quarantine (`FR-002`, `FR-005`, `FR-007`, `SC-002`, `T02`, `T13`)**: Editing a service, follow-up EGP fee or practice portrait in Clinic A leaves Clinic B untouched; historical prices cannot be mutated in place; doctors require explicit `pricing_delegated` to edit fees; cross-clinic buffered window conflicts fail `409` without leaking foreign clinic IDs; ambiguous same-name X31 schedule imports are quarantined before publish.

Ask each reviewer to explain in their own words:
1. How does the database and API prevent a founder or affiliated super-admin from self-approving a clinic or publishing an unreviewed sibling branch?
2. Why can two verified doctors with identical Arabic and English names never merge or collide during preview or schedule import?
3. How does immutable versioned pricing keep historical charges reproducible while letting Clinic A and Clinic B publish independent fees?

## Exercise 2 — Identify the safe response to Scenario 3 (US3 — licence lapse, suspension, X32 switch & continuity)

Review the Scenario 3 verification outputs (`test_suspension_continuity.py`, `clinic-directory.spec.ts` & `evidence.md`):
1. **X32 isolation switch (`FR-003`, `X32`)**: Disabling `clinic.published` on Clinic A synchronously evicts its cached preview (`404`), stops new bookings (`booking_allowed = false`), transitions booked synthetic obligations to `follow_up_required` and keeps Clinic B 100% live (`200`).
2. **Clinic suspension & licence lapse (`FR-003`, `SC-003`)**: Suspending Clinic A or expiring its verification licence while cached removes Clinic A from public preview immediately without affecting Clinic B. Reopening requires an unexpired approved verification.
3. **Authorised staff continuity list (`FR-003`, `FR-008`)**: Clinic A staff retain access to `GET /api/v1/clinics/{clinic_id}/continuity` while foreign clinic owners and outsiders receive indistinguishable `404`. Audit outages fail closed (`503`).

Ask each reviewer to explain in their own words:
1. What happens immediately to public preview, cached projections, new bookings and unaffected clinics when Clinic A's licence lapses or X32 is disabled?
2. Who can view the continuity list of booked patients, and how are foreign actors prevented from seeing any details?
3. What rollback control disables Feature 006 immediately without losing committed verification, pricing or audit records (`CLINIC_DIRECTORY_ENABLED=false`)?

## Reviewer sign-off record (leave blank until actual human execution)

| Reviewer | Role / independence check | Locale verified | Date (UTC) | Exercise 1 result | Exercise 2 result | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |

### Reviewer 1 notes

_Pending actual independent human reviewer walkthrough._

### Reviewer 2 notes

_Pending actual independent human reviewer walkthrough._
