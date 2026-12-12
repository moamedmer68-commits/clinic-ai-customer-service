# Phase 8 — isolated staging and recovery rehearsal

The owner authorized project-only changes. No machine configuration, external
projects, existing runtime data, real credentials or production services were
modified. The local rehearsal uses temporary synthetic files under the project
root (ignored .pytest-tmp-staging-* directory), and removes only its own scratch
directory at completion.

## Verified locally

Run from the project root:
    python deployment/verify_staging_recovery.py

The rehearsal seeds five SQLite databases (accounts/security, appointments,
handoffs, pending actions and LangGraph checkpoints) plus two synthetic source
files. It imports all 2,960 demo slots, books one against a synthetic account,
records an audit event, a handoff and a pending action, and writes a checkpoint.
After closing writers, SQLite's backup API takes copies; a SHA-256 manifest
verifies the copies before restoring to a fresh directory. The restored login
session, booking owner, counts, support state, audit, pending action and
checkpoint are verified by reopening the restored stores. Existing targets and
corrupted backups are refused. All three checks passed on 2026-12-12.

This is a synthetic recovery rehearsal, not a production backup utility.
It does not back up real PostgreSQL data or a live multi-service system.
Production requires consistent quiesced snapshots, access restrictions,
encryption, protected manifests, retention, session invalidation after restore,
RPO/RTO targets, monitoring and approved recovery procedures. The FAQ index is
derived and can be rebuilt; live Gemini indexing is not tested here.

## Hosted synthetic staging

compose.staging.yml is a standalone configuration (not an override of the main
Compose file). It uses isolated named volumes, PostgreSQL 16, the built API and
Nginx frontend. No ports are published; the internal network prevents normal
external provider access. Only synthetic fixtures are mounted read-only.
The placeholder credentials are deliberately non-production and no real .env
is required. Never use this configuration for real patient traffic.

The CI staging job validates config, starts a disposable stack, imports the
synthetic schedule, registers a synthetic account via the actual frontend
proxy, checks booking ownership and duplicate booking protection, restarts the
API and checks persistence. It then dumps PostgreSQL into a separate restore
database, checks recovered account/booking data, and disposes of only its
CI-specific containers and volumes. Local Docker Engine is unavailable, so
the actual container/restart/PostgreSQL dump-restore job is pending hosted
verification. The local configuration and script compilation passed.

Do not run the CI cleanup command against a production or shared project.
A hosted disposable staging pass does not establish a persistent approved
staging destination or authorize real-patient release.


### Continuation — staging evidence and staff security
Hosted CI run 48998174914 for e6e2612 passed all jobs, including disposable PostgreSQL staging import of 2,960 synthetic slots, frontend proxy authentication, API restart/persistence and database dump/restore. Named staff accounts, three backend-enforced roles, revocable hashed sessions, identity audit, staff login throttling and admin-only per-process metrics added. Local full Python suite 167 passed (two existing warnings), focused staff backend 3 passed, mocked staff browser suite 2 passed. See docs/STAFF_SECURITY.md. New revision hosted CI pending. Legacy mode retained for backward-compatible local demos; named rollout, production security/privacy, centralized alerting and real-data deployment remain open. No machine settings or existing .env changed.
