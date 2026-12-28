# Feature 007 entry evidence

Local worktree `.worktrees/007` on `feature/007-discover-providers`, based on `f60827e`. The owner requested work on 007 and 008 in parallel with both capabilities default-off. The [implementation roadmap](../../docs/master/IMPLEMENTATION_ROADMAP.md) requires entry evidence and verified predecessors or signed contracts before implementation.

| Evidence | Status | Record |
| --- | --- | --- |
| 005 bilingual shell | Available on the base | Reuse the existing shell primitives and follow its [handoff](../005-build-bilingual-shell/SESSION_HANDOFF.md) for remaining human review. |
| 006 directory dependency | Implemented on the base, review open | Local code and [versioned contract](../006-verify-clinic-directory/contracts/clinic-directory.openapi.yml) are available for reconciliation. The [handoff](../006-verify-clinic-directory/SESSION_HANDOFF.md) leaves T017 / SC-004 open. No approved CAT source contract that settles the projection gaps below was located. |
| Approved synthetic listings and bilingual relevance labels | Awaiting approval | [Candidate review input](review-fixtures.json) lists ten fictional references and 50 expected results. The rows are input for substantive owner review. |
| Signed schedule fixtures | Missing | The [feature plan](plan.md) requires a signed schedule fixture while 008 develops and permits date filtering only with live 008. |
| Named accountable reviewer and rollback owner | Pending assignment for 007 | The roadmap requires both roles before implementation. The independent bilingual walkthrough remains separate. |

## CAT source decisions needed

- The 006 SQL declares `areas` with globally unique `code` and no `governorate_id`. 007 models `governorates` and a parent-scoped area. Freeze an approved parent mapping or review an additive model change. Do not infer parent from textual display values or code prefixes.
- The 006 SQL constructs a service with an inner join to current pricing and only includes doctors with a resulting service. 007 requires safe comparison when a fee is absent. Agree whether the publication predicate can admit such an offering for this public use or whether portfolio eligibility hides it entirely while the comparison represents it as unavailable. Never disclose otherwise unpublished facts to satisfy a comparison.
- The 006 preview does not include approved alias provenance, and its nested `public_profile`, `address` and service labels require a CAT field allowlist. Freeze which approved fields can enter the index, ranking, cards and details and which catalogue owner reconciles their changes.

References for these decisions are the [CAT/SCH contract](contracts/interface.md), [canonical model](data-model.md) and [006 projection SQL](../../migrations/versions/004_verify_clinic_directory.sql). Programme decisions D01, D03 and D04 remain subject to their [risk register](../../docs/master/RISK_REGISTER.md) gates.
