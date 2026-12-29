# Feature 007 entry evidence

Local worktree `.worktrees/007` on `feature/007-discover-providers`, based on `f60827e`. The [owner's 0.3.0 decision](../../docs/master/OWNER_RATIFICATION_0.3.0.md) authorizes default-off isolated development against the 006 contract and the synthetic fixtures below. The decision retains the independent acceptance and release gates.

| Evidence | Status | Record |
| --- | --- | --- |
| 005 bilingual shell | Available on the base | Reuse the existing shell primitives and follow its [handoff](../005-build-bilingual-shell/SESSION_HANDOFF.md) for remaining human review. |
| 006 directory dependency | Authorized for isolated development | Use the [versioned contract](../006-verify-clinic-directory/contracts/clinic-directory.openapi.yml) at `f60827e`. The [006 handoff](../006-verify-clinic-directory/SESSION_HANDOFF.md) leaves T017 / SC-004 open. |
| Synthetic listings and bilingual relevance labels | Authorized for local development testing | [Review fixtures](review-fixtures.json) list ten fictional references and 50 draft expected results. Independent acceptance remains open. |
| Synthetic schedule fixtures | Authorized for local development testing | [Schedule fixtures](schedule-fixtures.json) exercise the SCH read boundary. The fixture never enables public date filtering. |
| Accountable reviewer and rollback owner | Owner retains local enablement and disablement decision | Final independent bilingual reviewers and production rollback ownership still require the applicable review. |

## CAT reconciliation for isolated development

- The 006 SQL declares `areas` with globally unique `code` and no `governorate_id`. The local catalog maps the four known synthetic area codes explicitly. It returns no governorate for an unmapped area. A reviewed taxonomy source is required before promotion.
- The 006 SQL constructs a service with an inner join to current pricing. Losing the last published fee withdraws that offering from search and comparison. Comparison reports an omitted reference without showing withdrawn facts and declines numeric comparison if an eligible input has no known compatible fee.
- The local catalog accepts explicitly approved synthetic alias inputs indexed by immutable public doctor UUID and excludes the unrestricted doctor alias array. Public response fields derive from current 006 previews with narrow typed keys. The adapter omits raw profile, evidence and internal IDs. The [versioned CAT contract](contracts/provider-discovery.openapi.yml) fixes the local public shape.

References for these decisions are the [CAT/SCH contract](contracts/interface.md), [canonical model](data-model.md) and [006 projection SQL](../../migrations/versions/004_verify_clinic_directory.sql). Programme decisions D01, D03 and D04 remain subject to their [risk register](../../docs/master/RISK_REGISTER.md) gates.
