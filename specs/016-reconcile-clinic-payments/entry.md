# Feature 016 local entry

Local development scope was authorized on 2026-12-29 from integrated revision `848c4d1` in the dedicated Feature 016 worktree. This slice uses synthetic tenants, a disposable PostgreSQL 16 schema, a local simulated hosted screen and signed sandbox events. Feature 024 remains an activation gate.

- Synthetic EGP quotes use half the total rounded up. A deposit secures a held appointment only after verified capture and a successful explicit 009 confirmation. The remaining amount can be paid at the clinic. Before payment the screen describes hold expiry, cancellation and staffed refund review. D07 merchant, accounting, tax and refund policies stay open.
- After checkout, read status or submit explicit confirmation against the frozen booking terms. A missing or expired hold, a changed term or an insufficient invoice balance creates a staffed review state when a capture exists.
- The 009 authority continues to own appointment capacity, history, idempotency, outbox versions, leasing, failures and replay. 012 owns existing invoices, receipt presentation, cash, expenses and drawer close. The electronic settlement does not contribute to the cash close.
- Roll back exposure by disabling the API flag and rebuilding without the frontend flag. Retain ledger, audit and unresolved exceptions. Run guarded downgrade only on disposable empty feature state.
- Open human decisions include D03, D04, D05 and D07, native Egyptian Arabic review, two independent acceptance walkthroughs, and the provider and accountant validation of production journal rules. This entry authorizes synthetic evidence only.
