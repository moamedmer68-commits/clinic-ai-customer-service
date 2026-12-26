# Planning validation · 2026-12-26

[Feature index](../FEATURE_INDEX.md) · [Progress](PLANNING_PROGRESS.md) · [Draft constitution](../.specify/memory/constitution.md)

**Result** · The 24 design packages are complete for review. This is a static assessment.
Product acceptance, contract freeze, security evidence, migration proof and release approval
remain open. The original [validation record](../docs/master/VALIDATION.md) describes the
earlier baseline only.

## Verification record

| Check | Evidence and limits |
| --- | --- |
| Scope | Compared 24 directory names and IDs with the [source map](../docs/master/REQUIREMENTS_TRACEABILITY.md). Seven Markdown files per feature including a contract and requirements checklist. 168 artifacts total. 001 unchanged against `dcef8de`. |
| Spec Kit | Version 1.5.1 project configuration, sequential numbering. Resolved the constitution and each new specification through the Python template resolver. Used setup_plan separately for 002–024. No extension hooks present. Each of 24 prerequisite checks with `--require-spec --json` returned the correct directory plus research, model, contracts and quickstart. No persistent feature pointer. |
| Content | 72 stories, 185 sequential feature-local FR entries and 384 checked review criteria. Checked no empty or identical whole artifacts, unresolved template markers, broken table widths or missing destinations among 681 local links within the packages. Individual FR numbers repeat by design. Qualify them with the feature ID. |
| Requirements | All 27 IDs and priorities matched against [product requirements](../docs/master/PRODUCT_REQUIREMENTS.md) and traceability. Each has one primary feature. BASE-01 is phase 0 entry evidence for 001. It adds no workplace operation. |
| Graph | Parsed direct edges from FEATURE_INDEX, traversed all paths, checked missing IDs and cycles. 023 transitively covers exactly 001–013 before its own gate. 024 requires 023. Each 014–022 activation follows the initial 024. Repeat readiness reviews are release checks outside this graph. |
| Data | Compared the selected record rows, types, scopes, relationships, keys and lifecycle rules with all 72 [dictionary](../docs/master/DATABASE_DESIGN.md) records. Reviewed the design gaps below. No DDL, migration or running database verification. |
| Interfaces | Matched 18 [API families](../docs/master/API_DESIGN.md) and reviewed the proposed operation paths, authorities and failure semantics. Shared surfaces call one owner. No generated server schema or live interoperability test. |
| UX | Compared 77 distinct [screen rows](../docs/master/SCREEN_INVENTORY.md) including route, roles, actions, four states and responsive criteria. 005 covers the shared shell and W01–W14. Full destination screens in pilot contracts include gated actions that must remain hidden until enabled. No rendered or assistive technology test yet. |
| Coverage | Checked 25 distinct [T scenarios](../docs/master/TESTING_STRATEGY.md) and 33 [X options](../docs/master/FEATURE_PORTFOLIO.md). Each X row appears once with its own priority, dependency and acceptance evidence. 014 also requires the complete [AI scorecard](../docs/master/AI_EVALUATION_PLAN.md) including E01–E18. No synthetic result or provider score is claimed. |
| Git | Planning branch only, path-limited Markdown commits. Reviewed changed paths, diff whitespace and common credential patterns. Excluded environment, runtime, cache and unrelated wizard files. No task list, code change, deployment, push or merge. |

## Coverage by owning feature

The screen column identifies affected views, including shared consumers. The scenarios
column points to integrated proofs, which can cover later options. Use the applicable
subset in a bounded rehearsal and record all remaining cases as outstanding.

| Feature | Programme IDs | Screens | API or boundary | Scenarios | Options | Decision gates |
| --- | --- | --- | --- | --- | --- | --- |
| [001](001-isolate-clinic-access/spec.md) | BASE-01, TEN-01 | I06 | ME TEAM ORG AUD | T09 T14 | — | D01 D02 |
| [002](002-migrate-legacy-stores/spec.md) | TEN-02 | Offline ledger | No new public API | T16 T17 T20 | — | D02 D04 D08 |
| [003](003-secure-account-lifecycle/spec.md) | IAM-01 | I01 I02 I03 I04 I05 | AUTH ME | T09 T15 | — | D02 D04 |
| [004](004-manage-workplace-grants/spec.md) | IAM-02 | I06 C05 A04 | TEAM ADM ME AUD | T09 T14 T21 | — | D02 D04 |
| [005](005-build-bilingual-shell/spec.md) | UX-01 | All profiles | No new public API | T13 T22 | — | D01 D02 |
| [006](006-verify-clinic-directory/spec.md) | ORG-01, ORG-02 | C01 C02 C03 C04 C05 C06 D02 A02 A03 | ORG TEAM ADM CAT | T01 T02 T13 T21 | X31 X32 | D01 D02 D03 D04 D05 |
| [007](007-discover-providers/spec.md) | CAT-01 | G01 G02 G03 G05 G06 G07 | CAT SCH | T01 T10 T13 | X24 X25 | D01 D03 D04 |
| [008](008-publish-doctor-inventory/spec.md) | APT-01 | D03 D04 D05 B01 | SCH | T02 T08 T13 | — | D03 D05 |
| [009](009-reserve-and-move-visits/spec.md) | APT-02 | B01 B02 B03 B04 B05 B06 | APT SCH | T03 T05 T06 T07 T10 | X30 | D03 D04 D05 |
| [010](010-manage-patient-visits/spec.md) | PAT-01 | B01 B02 B03 B04 B05 B06 P01 P02 P03 P13 | ME APT HELP | T06 T10 T13 T22 | — | D01 D03 D04 D05 |
| [011](011-fulfil-privacy-rights/spec.md) | PAT-02 | P12 A13 | ME ADM AUD | T15 T17 | — | D02 D04 D05 |
| [012](012-run-clinic-shift/spec.md) | OPS-01 | D01 D06 R01 R02 R03 R04 F01 F02 F03 | APT Q FIN | T03 T08 T11 T22 | — | D03 D04 D05 D07 |
| [013](013-govern-support-cases/spec.md) | OPS-02 | R05 R06 R07 A01 A02 A03 A04 A10 A11 A12 A13 S01 | HELP AUD ADM MSG | T09 T12 T21 T23 | — | D02 D04 D05 |
| [014](014-ground-clinic-reception/spec.md) | AI-01, AI-02 | C07 C08 P09 P10 R05 | AI CAT APT SCH HELP | T03 T04 T05 T06 T07 T10 T13 T23 | X09 | D03 D04 D05 D06 |
| [015](015-deliver-queue-updates/spec.md) | MSG-01 | P07 P08 P11 R04 R07 | Q MSG | T12 T18 | X01 X02 X03 X10 X11 X12 X13 X33 | D03 D04 D05 |
| [016](016-reconcile-clinic-payments/spec.md) | FIN-01 | P14 P15 F01 F02 F03 A06 | FIN RPT ADM | T11 T19 | X20 X21 X22 | D03 D04 D05 D07 |
| [017](017-extend-local-discovery/spec.md) | CAT-02 | G02 G04 G05 | CAT REV | T14 T24 | X15 X16 | D04 D09 |
| [018](018-delegate-patient-access/spec.md) | PAT-03 | P04 P05 | ME APT | T15 | X18 | D02 D03 D04 |
| [019](019-meter-subscriptions/spec.md) | FIN-02 | C09 A05 | SUB FIN ADM | T19 | — | D04 D07 |
| [020](020-administer-platform/spec.md) | ADM-01 | A01 A02 A03 A04 A05 A06 A07 A08 A09 A10 A11 A12 A13 S01 | ADM AUTH AUD SUB HELP | T14 T17 T21 | X26 | D01 D02 D04 D05 D07 D08 |
| [021](021-review-and-measure/spec.md) | ADM-02 | D07 D08 P06 A08 A09 A14 | REV RPT ADM | T11 T14 T21 | X23 | D04 D05 D07 |
| [022](022-connect-approved-channel/spec.md) | EXT-01 | C10 | EXT | T24 | X04 X05 X06 X07 X08 X14 X17 X19 X27 X28 X29 | D04 D05 D08 D09 |
| [023](023-rehearse-recovery/spec.md) | REL-01 | Enabled surfaces | No new public API | T01–T24 | — | D01 D02 D03 D04 D05 D06 D07 D08 |
| [024](024-validate-pilot/spec.md) | PIL-01 | Cohort | No new public API | T25 | — | D01 D03 D04 D05 D07 D08 |

## Conflict review and decisions proposed for contract freeze

| Intersection | Resolution and remaining evidence |
| --- | --- |
| Historical 001 and 002 | Preserve 001’s original branch and constitution references. Its research points to 002 for login. Follow IAM-01 under 003. Synthetic 002 can exercise target contracts in isolation. Real import requires signed 006 mappings and 008–009 constraints and must finish before exposure. |
| Identity and governance | 001 supplies the two reads. 003 owns identity, 004 owns grant effects and 006 verifies evidence. An applicant cannot approve themselves or grant operational access. A manager never grants a peer manager. Require live membership and branch rights, fresh MFA and independent sign-off for protected changes. |
| Branch proof | The dictionary verification target is clinic or doctor. Bind the branch and revision in a reviewed clinic evidence manifest for 006, or approve a stronger scoped relation before publication. Never accept a sibling branch by inheritance. |
| Catalogue and capacity | 007 consumes 008 without writing slots. 008 serialises global doctor publication. Same-branch alternatives may overlap as candidates. Only 009 commits buffered occupancy. Use the primary and a restricted yes/no foreign conflict result. All booking channels share replay, receipt and move semantics. 010 owns review UX. |
| Patient and staff | 012 limits D06 to permitted records even for a visible role. Doctors alone cannot create provisional identities. Never merge on shared phone. 018 requires evidence review before grant creation. No new unrestricted delegation approval route is assumed. |
| Privacy and files | 011 needs atomic one-use consumption evidence beyond file expiry. Resolve the proposed result marker and hold policy before delivery. Tombstones and revocations apply before restored access. Use authenticated file reads for each purpose. |
| Operations and messaging | 012 issues a number on check-in. 015 extends the same queue. Add an explicit live-offer guard per slot and a scoped stream cursor because per-patient uniqueness and ticket versions alone do not order competing offers or stream events. A waitlist invitation never holds a slot. |
| Cases and administration | 013 supplies pilot intake, masked activity and escalation without AI. 014 calls that service. 020 extends 004, 006, 011 and 013 using the same decision paths. Confirm independent reviewer evidence and revision snapshots for elevated changes. Clinic grants cannot widen platform cases. |
| Money | 012 owns the cash drawer. 016 extends it with hosted payment and refund evidence. Reconcile one close per branch, date and currency. Use immutable approval evidence for refunds. Reconcile late captures without reopening appointments. 019 owns plan terms and quota events, never patient authority. Clinic-level buckets cannot imply per-branch usage detail. |
| Metrics and extensions | 020 and 021 require signed metric contracts from phases 9–11, not live vendors. 021 owns published review summaries, the optional 017 rating facet consumes them. Route appeals through 013 pending contract approval. 022 callback routing excludes payment callbacks and requires separate scopes for every connector. |
| Pilot and release | Review open [legacy gaps](../docs/master/GAP_ANALYSIS.md). Require explicit scope ruling before deferring historical AI gates. No waiver follows from AI being off. 023 verifies the candidate, 024 records each written decision. Distinguish 1/3/10 clinics from later routine release percentages. |

### Negative tests required at delivery

For every private resource, repeat allow and deny checks under the
[permission matrix](../docs/master/AUTHORIZATION_MATRIX.md) with a wrong branch,
unrelated tenant, expired identity, changed actor, missing scope, recycled connection,
second replica and a direct request bypassing UI controls. Include nested files, job
leases, aggregates, streams, caches, exports and assistant retrieval. Require no private
result on policy failure, no unscoped fallback and no disclosure in diagnostics.
For public projections revoke eligibility while cached. For writes test competing grants,
replays, lost acknowledgments and unavailable dependencies. Preserve existing obligations.

## Review gates and reproducibility

All [D01–D09](../docs/master/RISK_REGISTER.md) remain open. Scope and brand, ratification,
identity policy, booking terms, legal basis and region, staffing, model approval, money,
capacity and expansion each need the named evidence in that register. The thresholds in
these packages are proposed acceptance criteria. Record approved changes against the
owning requirement, revise dependent contracts, and repeat this comparison.

For discovery on the planning branch, use a fresh PowerShell process at repository root.
This read-only check verifies artifact discovery. It does not execute the future test
commands documented in the quickstarts.

```powershell
git branch --show-current
git status --short --branch
$env:SPECIFY_FEATURE_NO_PERSIST = '1'
$env:SPECIFY_FEATURE = git branch --show-current
Get-ChildItem -Directory specs | Sort-Object Name | ForEach-Object {
    $env:SPECIFY_FEATURE_DIRECTORY = $_.FullName
    .venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json
    if ($LASTEXITCODE -ne 0) { throw $_.Name }
}
git diff --exit-code dcef8de -- specs/001-isolate-clinic-access
```

For the full static review compare the index edges, trace rows, unique X assignments,
screen and model cells with the source tables above. Review shared operations against
the authority table before accepting a contract change. Do not equate file discovery
or checklist completion with executing tests.
