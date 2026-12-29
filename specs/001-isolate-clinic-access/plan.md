# Implementation Plan: Isolate clinic access

**Branch** `feature/001-isolate-clinic-access` · **Date** 2026-12-26 · [Spec](spec.md) · [Master plan](../../MASTER_PLAN.md) · Proposed, no build authorisation

## Summary

Deliver a read-only private workplace directory to provisioned principals. Prove that a receptionist restricted to one branch and a doctor with different roles in two clinics cannot see unrelated records. No patient data, clinic creation, scheduling or new login UI in this change.

## Technical Context

|Dimension|Choice|
|---|---|
|Runtime and dependencies|Python 3.12, FastAPI, Pydantic, SQLAlchemy 2, psycopg, reviewed Alembic dependency|
|Storage and platform|PostgreSQL 16 Linux container in isolated CI, UTF-8, synthetic fixtures, no SQLite policy substitute|
|Type and tests|Web API slice, pytest unit, contract, two-session integration and permission regression|
|Performance and scale|Ten clinics, two branches each, two simultaneous sessions, 95% ≤300 ms for 100 reads, no off-scope records|
|Constraints|Server-derived authority, revocable individual identities, minimum fields, AR/EN labels, no dependency on AI or production credentials|

## Constitution Check

Apply the [constitution candidate 0.2.0-rc.1](../../.specify/memory/constitution.md) as the review baseline. Ratification is pending. This recheck covers the existing research and revised design against all five principles.

|Gate|Before research|After design|
|---|---|---|
|II, V · Bounded change and preservation|Only private directory required|Pass by design, additive routes, existing patient registration untouched|
|I · Isolation and least privilege|Named identity necessary|Pass by design, scoped roles, forced policies, denial contract and revocation rehearsal|
|III, V · Safe evidence|No live data, no rollout|Pass by design, synthetic quickstart and no production migration|
|IV · Bilingual and AI independence|Labels required, AI optional|Pass by design, labels returned in both languages and tests run without provider|

II has no visit writer here. III excludes real data and external processing. IV requires two independent bilingual reviews of duplicate-name references. V requires old-route regressions, restricted PostgreSQL, migration rehearsal and recorded failures and skips. No exceptions. Approve these constraints before building. Recheck against any later ratified constitution. Evidence of runtime success remains due.

## Project Structure

### Documentation (this feature)

[Research](research.md) → [model](data-model.md) → [HTTP contract](contracts/workplaces.md) → [validation guide](quickstart.md) and [requirements review](checklists/requirements.md).

### Source Code (repository root)

Proposed additions under `clinic_platform/identity/{models,principal}.py`, `clinic_platform/tenancy/{policy,repository,service,routes,models,cursors}.py`, `clinic_platform/audit/writer.py`, `migrations/versions/` and `tests/tenancy/`. Register the router in `main.py` behind a default-off flag. Adapt `support/staff_auth.py` named sessions through a reviewed mapping and reject shared tokens for these routes. Retain current root package layout. No changes to `frontend/` or graph expected here.

## Dependencies and validation

Baseline review and explicit D01/D02 entry decisions in [tasks](tasks.md) precede build. 002 owns migration, 003 owns account and session lifecycle, 004 owns grant changes. None is an upstream delivery dependency. Simulate their inputs in disposable fixtures. 005 may consume synthetic examples independently. Reconcile the adapter and revisions before any future integration.

Verify the identity link and denial contracts first. Build the isolated schema and transaction-local self and roster policies before the HTTP reads. Exercise separate connections for withdrawal races and a pool of one for reuse. Check the [permission matrix](../../docs/master/AUTHORIZATION_MATRIX.md) at the repository and HTTP boundaries. Stop on any cross-scope row, audit gap, ambiguous mapping or regression. Disable the router and withdraw its DB privileges to roll back. Keep additive records for reconciliation.
