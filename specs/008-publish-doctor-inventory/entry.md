# Feature 008 isolated development entry

The owner authorized provisional, default-off implementation in the project conversation on 2026-12-28. Scope, dependencies and approval boundaries are recorded in the [CareDesk 0.3.0 amendment](../../docs/master/OWNER_RATIFICATION_0.3.0.md). The local directory baseline is `f60827e` in `.worktrees/008`.

| Area | Authorized local evidence |
| --- | --- |
| Timezone and horizon | `Africa/Cairo` civil time and a 60-local-date publication horizon. Withhold unresolved dates. A repeated local hour needs an explicit UTC offset and a nonexistent local time cannot be published. |
| Duration and travel | Feature 006 versioned in-person service terms and buffers feed half-open offers. Local fixtures model travel as buffered occupancy. Reject overlapping cross-practice publication under the global doctor lock. |
| Closure and responsibility | Preview scoped synthetic commitment counts, recheck at confirmation and withdraw offers atomically. The confirming authorized actor owns the local resolution cases. Use synthetic held, confirmed, checked-in and in-service cases without changing the appointment store. Avoid live delivery and keep the outbox private. |
| Fees | Present effective Feature 006 EGP pricing and policy revisions with slot choices. Withhold a slot if its effective price is missing. |
| Fixtures and runtime | Disposable synthetic PostgreSQL 16, a non-owner runtime role, two independent clinics sharing a doctor UUID, synthetic commitment references, and no live systems or patient data. |
| Local rollback | The owner retains the local rollback decision. Unset `DOCTOR_INVENTORY_ENABLED` and `VITE_DOCTOR_INVENTORY_ENABLED`, and restart or rebuild the affected local process. Preserve committed schedule, receipt, audit and closure evidence. Disposable downgrade is guarded. |

The 006 merge gate and independent reviewer sign-offs remain open. Production D03/D05 policies, staffed continuity, privacy and recovery review, live visit/queue integration and release approval are separate gates.
