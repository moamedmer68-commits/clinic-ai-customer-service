# Owner amendment of the CareDesk Constitution

**Decision date** 2026-12-28 (Africa/Cairo) · **Version** 0.3.0

The project owner authorized a governance amendment that separates readiness for
isolated development from independent acceptance and production release. The
owner approved the following evidence for the two named features in the project
conversation on the decision date. This record transcribes that authorization.

| Feature | Approved local scope |
| --- | --- |
| 007 · Discover verified providers | Synthetic directory and schedule fixtures and proposed relevance labels for development testing. Use the 006 contracts at `f60827e` as the directory baseline. Keep date filtering conditional on the live 008 adapter. |
| 008 · Publish doctor inventory | Synthetic directory and schedule fixtures, Africa/Cairo, and the proposed scheduling, duration, closure and fee policies as provisional local defaults. Use the 006 contracts at `f60827e` as the directory baseline. |

## Rationale and review

The amendment lets the two features exercise their contracts on disposable
infrastructure while the organisation completes genuine acceptance and policy
review. It expands the workflow guidance and therefore increments the minor
version. The [0.2.0 ratification](OWNER_RATIFICATION_0.2.0.md) remains effective
for prior decisions. Apply the existing permission matrix, audit and isolation
principles, synthetic data boundary, bilingual design system, accessibility
gates and verification requirements to both features.

## Transition and compatibility

Continue the two existing branches from their pinned development dependency
and reconcile each implementation with its source contracts. Keep both
capabilities default-off and record fixture scope, test evidence, open reviews,
and reversible disablement in each feature entry and handoff. Revalidate against
the accepted dependency and signed policies before promotion. Differences in
authority, policy, public fields or UI behavior require reconciliation and
regression evidence. The approved scope covers the two named features.

The 006 branch stays unmerged until its documented gates, including
T017 / SC-004, are satisfied. Independent acceptance for 007 and 008 remains
subject to their documented reviewer requirements. Record actual evidence and
signatures when received. The applicable D01–D09 decisions, production access
and rollout gates retain their original scope. The current authorization covers
local development and commits only.
