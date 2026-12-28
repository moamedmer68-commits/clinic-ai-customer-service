# Feature 004 local development decision

The project owner approved implementation and reversible testing on isolated synthetic PostgreSQL 16 from integration revision `796b278`, using the existing Feature 001 and 003 identities and grants. The owner retains the local rollback decision. Independent bilingual reviewers remain unassigned and their acceptance remains pending.

| Area | Approved local scope |
| --- | --- |
| Recipient | A trusted synthetic provisioning adapter records independently verified email ownership against an existing Feature 003 staff UUID. Acceptance requires that same signed-in staff subject, the private invitation proof, and an active verified binding. Direct patient registration and the entered email alone confer no staff authority. |
| Invitation | A clinic and explicit branch are required for branch roles. The clinic-wide owner transfer is explicitly scoped to the clinic. Invites expire after 24 hours, are single-use and may be revoked or declined. Resend replaces the matching active invite and invalidates its proof. Duplicate live invites for the same recipient and scope conflict. |
| Delivery | The local application/test harness injects an isolated synthetic delivery adapter. The API does not return the proof to the inviter. An unavailable adapter fails closed. No production mail provider is configured. |
| Elevated grants | A different active owner of the same clinic with fresh MFA approves the proposal. The initiator and beneficiary cannot approve it. A proposal expires with the invitation; acceptance rechecks both owners' authority. This local rule preserves the independent-approval requirement when only one eligible owner exists. |
| Rollback | Turn off `WORKPLACE_GRANTS_ENABLED`; preserve audit history and investigate ambiguous links before restoring access. The disposable migration exercise rolls back an empty 004 state and verifies predecessor data survives. Committed grant/audit state requires a reviewed recovery procedure. |

Release, production identity verification, real delivery, legal compliance, independent acceptance and programme-wide D02/D04 decisions remain separately governed.
