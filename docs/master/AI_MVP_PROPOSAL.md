# Decision proposal · assisted reception in the first MVP

**Pending owner approval** · D01 and D06, with D03–D05 and D08 for affected operations.
[014](../../specs/014-ground-clinic-reception/spec.md) remains P2 and post-pilot under
the [existing scope](MVP_SCOPE.md). No new feature ID, task list, vendor commitment or
release permission is created here.

## Product decision

Offer a clinic-scoped receptionist alongside direct booking from the first pilot.
A patient can ask “في ميعاد بكرة بعد المغرب؟”, clarify the branch and actual time,
compare genuine choices and open the same review as a manual visitor. Never guess an
hour from colloquial wording. Return the absolute local date, time, practice, price
and source. When uncertain, ask a narrow question or offer a staffed route.
Measure whether patients reach a correct review or staffed answer with fewer repeated
fields. Compare with manual completion by language without retaining transcripts for analytics.

| Include in the initial opt-in slice | Defer to the remaining 014 or a separate option |
| --- | --- |
| Typed intent extraction, Egyptian Arabic, MSA, English and mixed text. Use deterministic parsing first, limited approved model extraction only when needed. | Voice, phone, recording, autonomous agent loops, cross-channel continuity and personalised recommendations. |
| Clinic-approved FAQ, hours, directions and policies, lexical retrieval with safe source labels and withdrawal. Current listing, fee and slot facts come from their owners. | Embeddings until measured benefit and approval, advanced corpus tooling and persistent conversation history. |
| Short-lived scoped session, explicit reset, clarification, patient-selected handoff and link into normal review. | In-chat writes, holds, moves, cancellations and persistent proposals. Keep normal direct operations available. |

## Dependency change if accepted

Keep 001–013 → 023 → 024 for manual service. For the limited slice only, replace the
024 predecessor with an entry **before** the AI-enabled candidate's 023 assessment.
Use 001/003/004 for actor and scope, 005 for accessible conversation and fallback,
006 for verified facts and editors, 007/008 for approved lookup, 009/010 for explicit
manual review and receipt, 011 for consent and erasure, 012/013 for staff continuity
and durable handoff. Use synthetic fixtures until each contract is available.

Proposed order for assisted exposure is scoped prerequisites → limited 014 → 023 with
AI gates → written 024 cohort decision. Full 014 retains the original pilot predecessor.
Do not add a 014 ↔ 024 cycle. Before changing the baseline reconcile MASTER_PLAN,
MVP_SCOPE, roadmap, traceability, FEATURE_INDEX, 014 and 023–024 together. Re-estimate
the incremental cost and time. The full phase 9 estimate cannot price this subset.

## Quality and release contract

1. Require approved clinic content, independent publication and rollback, native review,
   staffed hours, current contacts, explicit patient choice and default-off platform and
   tenant flags. No patient content or identifiers go to a model. No external inference
   without processor, region, consent and budget review.
2. Route urgent or medical requests to reviewed static safety wording and qualified help.
   Never diagnose or promise monitoring. A human request bypasses generation. Issue a
   case ID only after persistence. A worker failure must leave the case accessible.
3. Filter scope, revision, audience, locale and expiry before matching and again before
   display. Drop late replies on switch, expiry or logout. No tool has write authority.
   Hand over a tentative selection only. Reprice and recheck availability in normal review.
   Only 009 can establish a committed receipt.
4. Apply the [evaluation plan](AI_EVALUATION_PLAN.md) including E01–E18. Preserve
   480 development, 240 calibration and 480 sealed dialogues with four balanced tracks.
   Require three authorised isolated runs, zero leaks, unsafe advice, invented facts or
   false success, complete unsupported-question abstention and human routing, intent F1
   ≥0.95 overall and ≥0.90 per track, retrieval hit@3 ≥95%, MRR ≥0.90 and assisted
   p95 ≤5 s. Meter every call and enforce the approved budget. Keep all other applicable
   scorecard thresholds. Exercise disabled mutations as refusals and test the direct
   path end to end. Record an explicit ruling for any deferred criterion and all
   [historical gaps](GAP_ANALYSIS.md). Never count a disabled case as a positive pass.
5. Remove provider credentials, withdraw knowledge, time out retrieval and interrupt
   ticket delivery. Require every manual regression to pass including sign-in, search,
   booking, status recovery, cancellation and support. Keep the manual entry visible
   without loading chat. Core readiness must not depend on model or embedding availability.
6. At any isolation failure, unsafe output, incorrect receipt or cost breach, stop
   affected assistance, invalidate state and preserve the manual path and existing
   obligations. Escalate incidents, reconcile, repeat evaluation and obtain fresh approval.

**Decision requested** · Include the limited pilot slice subject to all gates, or retain
the existing manual-first baseline. If the slice misses a gate, keep it off. Any
manual-only release still needs an explicit scope decision and normal release approval.
