# Implementation Plan: Manage workplace grants

**Branch** `planning/complete-feature-specifications` · **Date** 2026-12-26 · [Spec](spec.md) · Design proposal

## Summary

Invite and withdraw branch access. Consume invitations inside the grant transaction. Programme phase 2 · IAM-02 · P0.

## Technical Context

Python 3.12, FastAPI, Pydantic and SQLAlchemy 2 in the proposed modular service. PostgreSQL 16 primary, reviewed Alembic revisions if state changes. React and TypeScript clients use versioned contracts.

- **Dependencies** · 001, 003. No credential verification for a clinic or doctor here. 006 owns publication. A grant never confers automatic patient history access.
- **Entry evidence** · [Approved local identity mapping and invitation policy](entry.md). Production identity and delivery require their own decision.
- **Surfaces** · I06, C05, A04
- **Storage and consistency** · Use the [model](data-model.md) under the minimum permitted role. No broad access for background work.
- **Verification** · T09, T14, T21 from the [testing strategy](../../docs/master/TESTING_STRATEGY.md). Use relevant slices in isolation, then repeat integrated at release.
- **Scale and acceptance** · Across 20 invitation races exactly one matching grant per valid invite survives, with zero orphaned clinics or successful cross-branch escalations. Apply the [performance plan](../../docs/master/PERFORMANCE_PLAN.md) for the enabled traffic tier.

## Constitution Check

Before research · [requirements traceability](../../docs/master/REQUIREMENTS_TRACEABILITY.md) assigns this boundary. Use synthetic inputs, preserve existing rights and deny missing authority. Approval gates D02, D04 remain open.

After design · The [contract](contracts/interface.md) and [validation guide](quickstart.md) cover the authority, failure path and evidence for the [draft principles](../../.specify/memory/constitution.md). No exception requested. Reject delivery if scenario 3 or an applicable negative permission test fails.

## Project Structure

### Documentation (this feature)

[Quality review](checklists/requirements.md) · [Research](research.md) · [Data model](data-model.md) · [Contract](contracts/interface.md) · [Quickstart](quickstart.md)

### Source Code (repository root)

Review `patient_accounts.py`, `security_controls.py`, `support/patient_routes.py`, `support/staff_auth.py`. Proposed phase locations include `clinic_platform/identity/sessions.py`. Only the bounded slice above belongs to this feature.

## Design sequence and recovery

Reuse 001 workplace discovery and roster. Lock membership and inviter, verify recipient, permission ceiling, clinic, branch and expiry, consume and audit with the grant. Serialize owner transfers with final-owner checks. Invalidate connection scopes, downloads and cursors on committed revision change.

**Proposed evidence** · Race two acceptances and revoke the inviter between issue and first use. Try peer-manager escalation, competing owner removals and a stale member page. Verify actor, reason and revision in audit after denial.

**Stop or rollback** · Incorrect link → disable new login cohort, quarantine ambiguous links, require fresh auth. Preserve committed facts and audit. Reconcile before reopening. The [roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) phase exit applies across its features.

## Permission intersection

Test an owner in A who works as a doctor in B. Switching to B must withhold manager controls even on a direct member edit. A manager may invite a receptionist only to an assigned branch. A manager grant requires an owner and separate reviewer. A suspended clinic invalidates outstanding access, and restoration needs a fresh session. Keep 001’s self projection as the sole workplace reader.

Review against [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md) · [multi tenancy](../../docs/master/MULTI_TENANCY.md).
