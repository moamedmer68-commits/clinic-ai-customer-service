# Implementation Plan: Secure account lifecycle

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Register, recover and revoke a single identity. Separate audience-bound sessions with revocation checks. Programme phase 2 · IAM-01 · P0.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 001. Direct patient signup remains independent of staff onboarding. Privacy intake links to 011 and reviewed legacy imports to 002.
- **Entry evidence** · Approved identity mapping and invite policy.
- **Surfaces** · I01, I02, I03, I04, I05
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T09, T15 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · All 20 paired recovery trials produce one use at most, no account disclosure and zero successful reads on a revoked device after withdrawal. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D02, D04 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [ratified constitution 0.2.0](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `patient_accounts.py`, `security_controls.py`, `support/patient_routes.py`, `support/staff_auth.py`. Proposed phase locations include `clinic_platform/identity/sessions.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Resolve legacy identity by approved mapping. Keep bearer compatibility isolated, reject mixed credentials, rotate fresh same-origin sessions at login and elevation with CSRF and origin checks. Apply shared throttling before challenge issue and verification. Require recent MFA for privileged actions and equivalent assurance on recovery.

**Proposed evidence** · Use the same phone with two accounts, replay a reset concurrently and open the old cookie on a second replica. Compare neutral replies, verify revocation, then exercise password change, factor loss and a missing delivery provider without issuing a bypass.

**Stop or rollback** · Incorrect link → disable new login cohort, quarantine ambiguous links, require fresh auth. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Compatibility cutover

Separate browser, legacy bearer and privileged origins. Use Secure, HttpOnly, audience-scoped cookies with reviewed SameSite policy. Store credential digests, bound challenge attempts and apply shared account and origin throttles. Never log reset input. On first verified login rehash legacy credentials if required. Keep old error envelopes during parallel contract checks. Sunset needs a full release comparison and 30 days of legacy usage evidence.

Review against [security and privacy](../../docs/master/SECURITY_AND_PRIVACY.md) · [gap analysis](../../docs/master/GAP_ANALYSIS.md).
