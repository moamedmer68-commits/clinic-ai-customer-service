# Independent reviewer walkthrough & release gates · 015 · Deliver queue updates

**Criteria** Plan entry evidence, `D03`/`D04`/`D05`, Feature 024 activation gate, `SC-001`, `SC-002`, `SC-003` (`T020`) · **Branch** `feature/015-deliver-queue-updates` · **Status** **OPEN — Awaiting human D03/D04/D05 approvals, external channel & retry-budget approval, native Egyptian Arabic review, and two independent human reviewer walkthroughs**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate channel approvals, language ratings, or reviewer sign-offs. Release readiness is satisfied only when authorised stakeholders and **two independent authorised human reviewers** (including a native Egyptian Arabic speaker) complete these checks and record signed outcomes below. External SMS, email, and web push delivery remain disabled locally; only offline simulated delivery was exercised.

## Gate 1 — Risk Register `D03` / `D04` / `D05`, Feature 024 & Channel Entry Evidence

- Risk decisions `D03` (data retention), `D04` (erasure/hold boundaries), and `D05` (residency/processors) approved for operational notifications.
- Approved external SMS, email, and web push providers/senders, template lock-screen privacy check, and production retry budgets (currently bounded at 3 local simulated attempts).
- Feature 024 rollout/activation gate and staffed desk continuity checklist signed.

| Gate | Owner / Role | Scope | Date (UTC) | Decision |
| --- | --- | --- | --- | --- |
| `D03`/`D04`/`D05` | Legal / Privacy (`TBD`) | Retention, erasure, residency, consent evidence for queue notices | `Pending` | **OPEN** |
| External Channels & Retry Budget | Operations & Security (`TBD`) | SMS/email/web push providers, sender IDs, generic lock-screen templates, retry limits | `Pending` | **OPEN** |
| Feature 024 Activation Gate | Release Owner (`TBD`) | Default-off cohort rollout, kill-switch & staffed continuity | `Pending` | **OPEN** |
| Native Egyptian Arabic Review | Native `ar-EG` Reviewer (`TBD`) | Copy review of `P07`, `P08`, `P11`, `R04`, `R07` labels, errors, and generic notices | `Pending` | **OPEN** |

## Gate 2 — Two Independent Human Reviewer Walkthroughs (`SC-003`)

Review [evidence.md](evidence.md), [queue-updates.openapi.yml](contracts/queue-updates.openapi.yml), and synthetic screenshots under ignored `frontend/test-results/queue-updates/`. Each reviewer must independently explain:
1. How US1 guarantees only the oldest eligible entry in the approved priority receives a 5-minute time-limited invitation into Feature 009 booking review without reserving capacity, and how US2 restricts live queue snapshots to self-only opaque peer counts with stale recovery (`>20s`) and immediate revocation denial.
2. How Scenario 3 (`T12`) handles permission withdrawal after an uncertain delivery acknowledgment without sending a repeat attempt while surfacing the unconfirmed/exhausted terminal state to authorised branch staff — without exposing another person's information or destination endpoint.

| Reviewer | Role / independence check | Locale verified | Date (UTC) | US1/US2 explanation | Scenario 3 safe response | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
