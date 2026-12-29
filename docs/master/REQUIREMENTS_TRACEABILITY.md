# Requirement to delivery map

[Requirements](PRODUCT_REQUIREMENTS.md) → [roadmap](IMPLEMENTATION_ROADMAP.md) → [screens](SCREEN_INVENTORY.md) and [interfaces](API_DESIGN.md) → [verification](TESTING_STRATEGY.md). IDs refer to programme requirements. Screen IDs such as A01 are distinct from findings in the [repository audit](REPOSITORY_AUDIT.md). Pilot scope takes precedence over later optional capabilities.

|Requirement|Phase|Priority|Screens and interfaces|Scenario evidence|Spec proposal|
|---|---:|---|---|---|---|
|BASE-01|0|P0|Audit and release governance|Review|001|
|TEN-01|1|P0|I06, TEAM ME ORG AUD|T09 T14|001|
|TEN-02|1|P0|Database and migration|T16 T17 T20|002|
|IAM-01|2|P0|I01–I05, AUTH|T09 T15|003|
|IAM-02|2|P0|I06 C05 A04, TEAM ADM|T09 T14 T21|004|
|UX-01|3|P0|All screens, component library|T13 T22|005|
|ORG-01|4|P1|C01–C03 D02 A02–A03, ORG ADM|T01 T21|006|
|ORG-02|4|P1|C04–C06, TEAM ORG CAT|T01 T02 T13|006|
|CAT-01|5|P1|G01–G03 G05–G07, CAT SCH|T01 T10 T13|007|
|CAT-02|5|P2|G02 G04 G05, CAT REV|T14 T24|017|
|APT-01|6|P0|D03–D05 B01, SCH|T02 T08 T13|008|
|APT-02|6|P0|B01–B06, APT SCH|T03 T05 T06 T07 T10|009|
|PAT-01|7|P1|P01–P03 P13 B01–B06, ME APT HELP|T06 T10 T13 T22|010|
|PAT-02|7|P0|P12 A13, ME ADM AUD|T15 T17|011|
|PAT-03|7|P2|P04–P05, ME APT|T15|018|
|OPS-01|8|P1|D01 D06 R01–R04 F01–F03, APT Q FIN|T03 T08 T11 T22|012|
|OPS-02|8|P1|R05–R07 A01–A04 A10–A13 S01, HELP AUD ADM MSG|T09 T12 T21 T23|013|
|AI-01|9|P2|C07–C08 P09–P10, AI CAT|T04 T10 T13 T23|014|
|AI-02|9|P2|P09 R05, AI APT HELP|T03–T07 T23|014|
|MSG-01|10|P2|P07–P08 P11 R04 R07, Q MSG|T12 T18|015|
|FIN-01|11|P2|P14–P15 F01–F03 A06, FIN RPT|T11 T19|016|
|FIN-02|11|P2|C09 A05, SUB FIN|T19|019|
|ADM-01|12|P2|A01–A13 S01, ADM AUTH AUD SUB HELP|T14 T17 T21|020|
|ADM-02|12|P2|D07–D08 P06 A08–A09 A14, REV RPT|T11 T14 T21|021|
|EXT-01|13|P3|C10 and feature portfolio, EXT|T24|022|
|REL-01|14|P0|All released surfaces|T01–T24|023|
|PIL-01|15|P1|Pilot scorecard|T25|024|

## Spec Kit feature boundaries

Only [001](../../specs/001-isolate-clinic-access/spec.md) is an active design. The remaining entries below are proposed independent specifications, not created directories, approvals or execution order. Allocate the next available sequential ID on actual specification. Split further when a pilot subset and a later enhancement are independently testable. Use the owning phase entry and exit criteria, then the listed scenarios for the feature. Never generate one task list for the whole programme.

|Candidate|Bounded requirement IDs|Independent acceptance slice|
|---|---|---|
|`001-isolate-clinic-access`|TEN-01|Two workplace reads and withdrawal only. Baseline review is a prerequisite.|
|`002-migrate-legacy-stores`|TEN-02|Reconcile a synthetic source and prove restore before real imports.|
|`003-secure-account-lifecycle`|IAM-01|Register, recover and revoke a single identity.|
|`004-manage-workplace-grants`|IAM-02|Invite and withdraw branch access.|
|`005-build-bilingual-shell`|UX-01|Bilingual shell and accessible component samples.|
|`006-verify-clinic-directory`|ORG-01, ORG-02|Approve and unpublish one clinic and its assignments.|
|`007-discover-providers`|CAT-01|Find and compare two approved doctors without login.|
|`008-publish-doctor-inventory`|APT-01|Publish bounded schedule across two practices.|
|`009-reserve-and-move-visits`|APT-02|Commit, replay, cancel and move through the same authority.|
|`010-manage-patient-visits`|PAT-01|Complete and retrieve a visit in both languages.|
|`011-fulfil-privacy-rights`|PAT-02|Export and erase with a legal hold exception.|
|`012-run-clinic-shift`|OPS-01|Operate one branch shift including cash.|
|`013-govern-support-cases`|OPS-02|Acknowledge a complaint without assistant availability.|
|`014-ground-clinic-reception`|AI-01, AI-02|Answer or escalate from one approved corpus and confirm via the booking authority.|
|`015-deliver-queue-updates`|MSG-01|Offer one released slot and privately track the queue.|
|`016-reconcile-clinic-payments`|FIN-01|Reconcile one capture, failure and partial refund.|
|`017-extend-local-discovery`|CAT-02|Test area fallback and insurer validity after pilot.|
|`018-delegate-patient-access`|PAT-03|Withdraw delegation before confirmation. Favorites can ship separately.|
|`019-meter-subscriptions`|FIN-02|Change plan without losing upcoming visits.|
|`020-administer-platform`|ADM-01|Review one privileged decision with evidence and rollback.|
|`021-review-and-measure`|ADM-02|Publish an eligible review and a suppressed aggregate.|
|`022-connect-approved-channel`|EXT-01|Approve one connector only. Repeat separately for each extension.|
|`023-rehearse-recovery`|REL-01|Restore, reconcile, exercise outage and measure targets.|
|`024-validate-pilot`|PIL-01|Assess one consented cohort and sign its outcome.|

## Additional coverage and scope rules

- X01–X33 have their own phase, cost and acceptance test in the [feature register](FEATURE_PORTFOLIO.md). P2 marketplace and patient extensions use their owning capability after pilot. No dependency on AI for IAM, CAT, SCH, APT, HELP or privacy.
- Engineering constraints cut across all requirements. Apply [isolation](MULTI_TENANCY.md), [privacy](SECURITY_AND_PRIVACY.md), [language](LOCALIZATION_PLAN.md), [accessibility](ACCESSIBILITY_PLAN.md), [cost](COST_ESTIMATION.md) and [operational readiness](DEVOPS_PLAN.md) to each affected feature.
- User brief sections 0–2 map to BASE and [gap analysis](GAP_ANALYSIS.md), 3–4 to TEN and IAM, 5–8 to ORG, CAT, APT, PAT, OPS and ADM, 9 to AI, 10 to TEN-02 and APT, 11–12 to UX, 13–14 to EXT and FIN, 15–17 to REL, 18 to all phase rows and PIL, 19–20 to [master index](../../MASTER_PLAN.md) and [validation](VALIDATION.md).
