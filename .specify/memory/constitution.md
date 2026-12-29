# CareDesk Constitution

Owner-ratified constitution based on the Egypt pilot proposal. CareDesk is the working
name. Release scope and operating limits require their own approvals. Existing Git
instructions remain effective.

## Core Principles

### I. Establish the actor and protect every workplace

Derive identity, audience, clinic, branch, permission and resource ownership on the server.
Deny missing required context. A named principal may discover only their own active
assignments before selecting a workplace. A public listing grants no private access.
Require the selected clinic and permitted branch for a private roster. Personal and
platform operations require their own explicit audience and purpose. Null scope never
confers global access. Recheck at each read, page, commit, download, stream and job.
Apply scoped references and forced row policies to tenant records with a non-owner
runtime role without bypass privileges. Prove
pool reset, next-request withdrawal and identical absent and inaccessible results.
Never merge records by display name or phone. Keep public fields separate from private data.
Record sensitive allows and denials with minimal actor, scope when known, reason, time
and correlation. A failed required audit blocks disclosure. Preserve denials outside a
rolled-back business transaction without copying a guessed foreign identifier.

### II. Preserve authoritative outcomes and continuity

One writer owns a visit across all channels. Revalidate buffered doctor capacity across
clinics, the beneficiary, terms, grant and expiry under lock. Require explicit acceptance.
Commit history, receipt, audit and outbox with the effect. Protect retries and the original
visit on a failed move. A delivery, model reply or browser redirect cannot prove success.
Keep direct booking, receipt lookup and human support available during optional outages.

### III. Minimise data and constrain automation

Collect only purpose-bound data. Keep secrets and real patient content out of logs,
fixtures, commits and model context. Use synthetic fixtures. Any proposed external
inference requires separate approval of the processor, purpose, location and sanitisation
boundary. Send only allowlisted non-identifying inputs or take a deterministic fallback.
Require named privileged
accounts, fresh step-up and independent decisions where the permission matrix requires them.
Test consent withdrawal, restricted holds, erasure and restore. Models may suggest intent
and candidate fields only. A trusted service constructs any proposal from current facts.
Only an authorised explicit decision can reach the owning command. Use approved scoped
evidence, deterministic confirmation and a staffed fallback.
Exclude diagnosis, prescribing and clinical triage.

### IV. Design for both languages and equal access

Cover Arabic RTL, English LTR, mixed names, local dates, prices and explicit time zones.
Review Egyptian Arabic with native speakers. Preserve safe choices through interruption,
announce status and errors and restore focus. Target WCAG 2.2 AA with keyboard, zoom,
assistive technology and responsive trials. Block unresolved AA failures, critical or
serious accessibility findings and ambiguous receipts. A UI capability controls display
only. Clear obsolete private views on authority changes and never replay a write on
language switch. A synthetic shell may demonstrate these behaviours without server writes.

### V. Keep contracts maintainable and prove change

Give each rule one owning module. Version interfaces, preserve legacy rights and compare
old and new behaviour before retirement. Require a reason and a simpler alternative for
new infrastructure. Use reviewed additive migrations, reconciled backfills and recovery
proof before contraction. Exercise affected regressions, negative permissions, bilingual
journeys and failure recovery with synthetic data. For persistence and concurrency,
require tests against the target engine under the restricted runtime role. Record
revision, scope, failures and skips. A skipped check cannot establish readiness.

## Architecture and release constraints

Use the [decision record](../../docs/master/ARCHITECTURE_DECISIONS.md) as a proposed
baseline. Review deviations against the [permission matrix](../../docs/master/AUTHORIZATION_MATRIX.md)
and [programme requirements](../../docs/master/REQUIREMENTS_TRACEABILITY.md).
Require a named rollback owner, staffed continuity, privacy review and measured recovery
before exposure. Repeat readiness and cohort gates for every extension. Never infer consent
for deployment, live imports, billing or provider use from a design.

## Development workflow and review

Follow [AGENTS.md](../../AGENTS.md) and [CLAUDE.md](../../CLAUDE.md). Check branch and
status before editing and committing. Use dedicated feature, fix and refactor branches.
Never implement on main. Review scoped diffs, preserve user work and use focused Conventional
Commits. Never force push, auto-merge to main or delete a branch without explicit approval.
Check the constitution before research and after design. Link requirements, contracts,
failure scenarios, evidence and unresolved decisions in each review.

### Isolated local development and acceptance

An owner decision may authorize bounded local development, define provisional
policies and identify an exact revision as a development dependency. Record the
scope, dependency revision, synthetic fixtures, rollback procedure and tests in
the feature entry and handoff. Use disposable infrastructure and keep the
capability default-off. All authority, privacy, correctness and accessibility
principles apply to this work.

Keep independent human acceptance and the production release decision separate.
Retain required independent reviews, signatures and applicable merge gates for
each feature. Before production exposure, satisfy the applicable policy,
continuity, privacy, recovery and rollout approvals. Record what was exercised
locally and which acceptance or release evidence remains open.

## Governance

The owner records ratification and any superseded guidance. Until then retain prior approvals
and record discrepancies. Amend by reviewed proposal with rationale, affected features,
compatibility and transition plan, security and design review as applicable, and dated owner
decision. Increment major for incompatible changes, minor for new or expanded principles and
patch for clarifications. Reviewers must record violations and block affected delivery until
resolved. Revisit dependent plans on every amendment.

[D01 and D02](../../docs/master/RISK_REGISTER.md) are approved for the bounded Feature 001
development scope. The [0.2.0 ratification](../../docs/master/OWNER_RATIFICATION_0.2.0.md)
and [0.3.0 amendment](../../docs/master/OWNER_RATIFICATION_0.3.0.md) record the bounded
decisions. Broader programme decisions remain open.

**Version** 0.3.0 | **Ratified** 2026-12-27 | **Last Amended** 2026-12-28
