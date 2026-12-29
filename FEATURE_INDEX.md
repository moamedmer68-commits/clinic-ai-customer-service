# CareDesk · feature index

[Master plan](MASTER_PLAN.md) · [Programme map](docs/master/REQUIREMENTS_TRACEABILITY.md) · [Roadmap](docs/master/IMPLEMENTATION_ROADMAP.md) · [Validation](specs/PLANNING_VALIDATION.md) · [Progress](specs/PLANNING_PROGRESS.md)

**2026-12-26 · 24 specifications and 24 technical plans ready for review.** All remain
proposals. Status describes this programme, independently of existing application code and
historical tests. Each name opens the specification. Each design links the research, model,
contract, quickstart and requirements review. No tasks generated or execution authorised.

## Portfolio

| ID | Feature name | Description | Priority | Direct dependencies | Development phase | Specification | Technical planning | Tasks | Implementation | Testing |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 001 | [Isolate clinic access](specs/001-isolate-clinic-access/spec.md) | Two workplace reads and withdrawal only. Baseline review is a prerequisite. | P0 | Baseline | 1 | Draft complete | [Design complete](specs/001-isolate-clinic-access/plan.md) | None | Not started | Not run |
| 002 | [Reconcile legacy stores](specs/002-migrate-legacy-stores/spec.md) | Reconcile a synthetic source and prove restore before real imports. | P0 | 001 | 1 | Draft complete | [Design complete](specs/002-migrate-legacy-stores/plan.md) | None | Not started | Not run |
| 003 | [Secure account lifecycle](specs/003-secure-account-lifecycle/spec.md) | Register, recover and revoke a single identity. | P0 | 001 | 2 | Draft complete | [Design complete](specs/003-secure-account-lifecycle/plan.md) | None | Not started | Not run |
| 004 | [Manage workplace grants](specs/004-manage-workplace-grants/spec.md) | Invite and withdraw branch access. | P0 | 001, 003 | 2 | Draft complete | [Design complete](specs/004-manage-workplace-grants/plan.md) | None | Not started | Not run |
| 005 | [Build the bilingual shell](specs/005-build-bilingual-shell/spec.md) | Bilingual shell and accessible component samples. | P0 | Baseline + samples | 3 | Draft complete | [Design complete](specs/005-build-bilingual-shell/plan.md) | None | Not started | Not run |
| 006 | [Verify the clinic directory](specs/006-verify-clinic-directory/spec.md) | Approve and unpublish one clinic and its assignments. | P1 | 001, 003, 004, 005 | 4 | Draft complete | [Design complete](specs/006-verify-clinic-directory/plan.md) | None | Not started | Not run |
| 007 | [Discover verified providers](specs/007-discover-providers/spec.md) | Find and compare two approved doctors without login. | P1 | 005, 006 | 5 | Draft complete | [Design complete](specs/007-discover-providers/plan.md) | None | Not started | Not run |
| 008 | [Publish doctor inventory](specs/008-publish-doctor-inventory/spec.md) | Publish bounded schedule across two practices. | P0 | 001, 003, 004, 006 | 6 | Draft complete | [Design complete](specs/008-publish-doctor-inventory/plan.md) | None | Not started | Not run |
| 009 | [Reserve, move and cancel visits](specs/009-reserve-and-move-visits/spec.md) | Commit, replay, cancel and move through the same authority. | P0 | 003, 004, 006, 008 | 6 | Draft complete | [Design complete](specs/009-reserve-and-move-visits/plan.md) | None | Not started | Not run |
| 010 | [Manage patient visits](specs/010-manage-patient-visits/spec.md) | Complete and retrieve a visit in both languages. | P1 | 003, 005, 007, 009 | 7 | Draft complete | [Design complete](specs/010-manage-patient-visits/plan.md) | None | Not started | Not run |
| 011 | [Fulfil privacy rights](specs/011-fulfil-privacy-rights/spec.md) | Export and erase with a legal hold exception. | P0 | 002, 003, 005, 007, 009 | 7 | Draft complete | [Design complete](specs/011-fulfil-privacy-rights/plan.md) | None | Not started | Not run |
| 012 | [Run a clinic shift](specs/012-run-clinic-shift/spec.md) | Operate one branch shift including cash. | P1 | 003, 004, 005, 006, 009 | 8 | Draft complete | [Design complete](specs/012-run-clinic-shift/plan.md) | None | Not started | Not run |
| 013 | [Govern support cases](specs/013-govern-support-cases/spec.md) | Acknowledge a complaint without assistant availability. | P1 | 003, 004, 005, 006, 009 | 8 | Draft complete | [Design complete](specs/013-govern-support-cases/plan.md) | None | Not started | Not run |
| 014 | [Ground clinic reception](specs/014-ground-clinic-reception/spec.md) | Answer or escalate from one approved corpus and confirm via the booking authority. | P2 | 009, 010, 011, 012, 013, 024 | 9 | Draft complete | [Design complete](specs/014-ground-clinic-reception/plan.md) | None | Not started | Not run |
| 015 | [Deliver queue updates](specs/015-deliver-queue-updates/spec.md) | Offer one released slot and privately track the queue. | P2 | 009, 010, 011, 012, 013, 024 | 10 | Draft complete | [Design complete](specs/015-deliver-queue-updates/plan.md) | None | Not started | Not run |
| 016 | [Reconcile clinic payments](specs/016-reconcile-clinic-payments/spec.md) | Reconcile one capture, failure and partial refund. | P2 | 009, 010, 011, 012, 013, 024 | 11 | Draft complete | [Design complete](specs/016-reconcile-clinic-payments/plan.md) | None | Not started | Not run |
| 017 | [Extend local discovery](specs/017-extend-local-discovery/spec.md) | Test area fallback and insurer validity after pilot. | P2 | 007, 024 | 5 | Draft complete | [Design complete](specs/017-extend-local-discovery/plan.md) | None | Not started | Not run |
| 018 | [Delegate patient access](specs/018-delegate-patient-access/spec.md) | Withdraw delegation before confirmation. Favorites can ship separately. | P2 | 010, 011, 024 | 7 | Draft complete | [Design complete](specs/018-delegate-patient-access/plan.md) | None | Not started | Not run |
| 019 | [Meter subscriptions](specs/019-meter-subscriptions/spec.md) | Change plan without losing upcoming visits. | P2 | 012, 016, 024 | 11 | Draft complete | [Design complete](specs/019-meter-subscriptions/plan.md) | None | Not started | Not run |
| 020 | [Administer the platform](specs/020-administer-platform/spec.md) | Review one privileged decision with evidence and rollback. | P2 | 006, 013, 024 | 12 | Draft complete | [Design complete](specs/020-administer-platform/plan.md) | None | Not started | Not run |
| 021 | [Review and measure outcomes](specs/021-review-and-measure/spec.md) | Publish an eligible review and a suppressed aggregate. | P2 | 012, 013, 020, 024 | 12 | Draft complete | [Design complete](specs/021-review-and-measure/plan.md) | None | Not started | Not run |
| 022 | [Connect one approved channel](specs/022-connect-approved-channel/spec.md) | Approve one connector only. Repeat separately for each extension. | P3 | 015, 020, 024 | 13 | Draft complete | [Design complete](specs/022-connect-approved-channel/plan.md) | None | Not started | Not run |
| 023 | [Rehearse release and recovery](specs/023-rehearse-recovery/spec.md) | Restore, reconcile, exercise outage and measure targets. | P0 | 002, 010, 011, 012, 013 | 14 | Draft complete | [Design complete](specs/023-rehearse-recovery/plan.md) | None | Not started | Not run |
| 024 | [Validate a controlled pilot](specs/024-validate-pilot/spec.md) | Assess one consented cohort and sign its outcome. | P1 | 023 | 15 | Draft complete | [Design complete](specs/024-validate-pilot/plan.md) | None | Not started | Not run |

## Delivery order

IDs follow the source map. Phase numbers are workstreams. The dependencies above are a
proposed sequencing of design slices for a manual-first pilot. They include the first
pilot as an activation gate for optional work. Readiness and approval must be repeated
for each extension. No extension is a prerequisite for its own initial pilot.

| Stage | Order and conditions |
| --- | --- |
| Baseline | Review BASE-01, the gap record, D01 and the draft constitution. Approve a bounded scope before any task generation. |
| Foundations | 001 → 002 for a synthetic migration rehearsal. Start 003 → 004 after 001 using signed identity mapping. In parallel 005 can start from frozen samples after baseline review. |
| Supply | 006 after access, identity and shell. Require D02–D05 as applicable. Revisit 002 with target mappings before any real transfer. |
| Discovery and scheduling | 007 in parallel with 008 → 009. The [owner decision](docs/master/OWNER_RATIFICATION_0.3.0.md) approves synthetic fixtures for isolated 007 and 008 development. Date filtering and patient booking require the live adapter. |
| Patient and clinic | 010 and 011 alongside 012 and 013. Integrate 013 into patient help and closure handling before release. Minimum access, privacy, cash and approval controls ship with the pilot. |
| First release gate | 023 covers the full 001–013 closure. Only a written go decision can admit 024. A passed rehearsal alone grants no release permission. |
| After pilot | 014, 015, 016, 017 and 018 can proceed independently once their gates pass. 019 consumes 016. 020 requires phase 9–11 metric contracts, then 021. Enable the rating facet of 017 only with 021. |
| Extensions | 022 uses the communications example. Substitute the selected connector’s signed prerequisites, including 016 or 019 where relevant. Repeat 023 and a scoped 024 for every activation. |

### How to interpret the baseline

The original master index, validation record and feature 001 capture the earlier planning
state. Preserve them as history. References to `main` and an empty constitution in 001
are historical. Its research mentions sign-in under 002. The programme map assigns 002
to migration and **003 to account lifecycle**. BASE-01 is the prerequisite associated
with 001, not an extra feature. The current working branch is
`planning/complete-feature-specifications`.

Priority follows the requirement map even when a phase has mixed priorities. For example,
011 is P0 in phase 7, while 018 is P2 in the same phase. X32 is a P0 control within 006.
X04 remains a P2 opportunity subject to the phase 13 selection process. The
[portfolio register](docs/master/FEATURE_PORTFOLIO.md) governs individual options.
See the [decision register](docs/master/RISK_REGISTER.md) for D01–D09.
