# Feature 015 isolated development entry

2026-12-29 · `feature/015-deliver-queue-updates` · `chore/integrate-013-014` @ `848c4d1` · worktree `.worktrees/015`.

The owner authorized default-off local work with synthetic fixtures and simulated delivery. Risk decisions D03–D05, the Feature 024 activation gate, native Egyptian Arabic review, two independent human reviewers, external channel approval, and release remain open.

| Spec Kit analysis finding | Local implementation decision |
| --- | --- |
| A1 · The queue data model also describes Feature 012's writer. | Reuse Feature 012 for arrival, queue numbers and transitions. An authenticated polling snapshot runs identity checks on every read and replaces stale data without a cursor. Use a five-second interval and clear an unavailable view by 20 seconds. Hide wait estimates until the reliability rule has measured evidence. |
| A2 · The contract does not name a released-slot matching endpoint or describe the review payload. | The branch-scoped matching command accepts a released slot ID and elects by server priority, ascending creation time and ID. Initial local development assigns equal priority. The offer expires after five minutes at most. Acceptance returns a current Feature 009 review selection. Feature 009 owns booking and confirmation. |
| A3 · The plan lists external channel verification and retry approval as entry evidence. | Use purpose consent owned by Feature 011, verify against existing account contact evidence where applicable, and accept only local synthetic adapter outcomes. The bounded local retry budget is three attempts. Unverified channels cannot send. |
| A4 · The model predates Feature 013's durable notification table. | Extend durable notifications additively with typed scope and diagnostic state, preserving existing support rows. The SQL migration references `012_ground_clinic_reception` deterministically. |

Unset `QUEUE_UPDATES_ENABLED` and rebuild without `VITE_QUEUE_UPDATES_ENABLED=1` to disable the extension. Keep Feature 009 booking, Feature 012 check-in, and Feature 013 support available. Preserve operational and audit history. Use disposable PostgreSQL for migration rollback verification.
