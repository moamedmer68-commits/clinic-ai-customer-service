# Business model · hypotheses for owner validation

All prices, costs and conversion assumptions are invented planning scenarios in EGP or explicitly stated USD. They carry no market, legal or tax assurance. Validate willingness to pay with 10 single-site and 5 multi-site practices before selling. Test appointment continuity, retention and gross margin before raising quotas. [Unit economics](COST_ESTIMATION.md) and [optional capabilities](FEATURE_PORTFOLIO.md).

## Proposed packaging

Patients browse and book free. Entitlements limit optional services and onboarding, never authorise access to patient data. Staff security, privacy, bilingual access and an exit path apply at every level. The pilot uses a manually approved no-charge agreement with measured usage. Phase 11 introduces automation.

|Plan|Monthly EGP|Branches / doctors / staff|Assisted conversations/month|Enabled value when released|
|---|---:|---|---:|---|
|Free|0|1 / 1 / 1|0|Approved listing, direct booking, basic agenda, in-account confirmations. Test sustainable support limits before open enrolment.|
|Basic|990|1 / 3 / 5|0|Phone and walk-in desk, shift close, cash receipts and email templates|
|Professional|2,490|2 / 8 / 15|300|Approved AI, queues, waitlist, basic reports, opt-in paid messaging and checkout|
|Premium|5,490|5 / 25 / 50|1,000|Branch comparisons, advanced reconciliation, approved integrations, priority support and brand assets|
|Enterprise|From 12,000|Negotiated with explicit caps|2,000 baseline|Contracted service levels, data residency review, custom governance, optional white label|

Caps count active clinic assignments, distinct doctors within that tenant and accepted staff seats. Invitations reserve a seat until expiry. Propose EGP 600/extra branch/month for paid plans after pricing review. Approve expense before sending paid messages. Reserve AI quota atomically per unique assisted conversation, release unused reservations, count no deterministic-only turn, show 70/90/100% usage, cap turns and tokens, and require explicit spend approval for packs. A clinic may set a lower budget. On exhaustion show booking and support links.

## Commercial lifecycle

- Trial 14 days from approval, Professional features with 30 AI conversations where approved. No implicit payment conversion. Show price, billing date, usage, tax treatment pending local review and renewal consent. On expiry revert to eligible free scope or restricted continuity mode.
- Monthly billing by default. Offer annual prepayment at a proposed 10% discount only after testing retention and refund liability. Store UTC period boundaries and display Cairo dates. One versioned plan and one current period per clinic.
- Preview prorated upgrade in minor units, require owner step-up, activate after verified collection, issue receipt and audit once. Downgrade at renewal after owner reviews branches, staff and active visits. Prevent destructive automatic deletion. Freeze excess new capacity and finish existing obligations if the tenant has not resolved overages.
- Payment failure enters past due with proposed reminders on days 0, 3 and 6. After seven days restrict paid features and new expansion. Keep existing visit access, rescheduling, cancellation, privacy and financial reconciliation available. Restore once verified, reconcile ambiguous callbacks. No silent retry with a new invoice.
- Owner cancellation takes effect at term end. Offer export and explain remaining visits, refunds and data retention. Assign continuity owner before unpublishing. Separate patient cancellation, SaaS cancellation and account erasure. Display any deposit policy before acceptance. Require explicit acceptance for changed fees. Reconcile every settled refund against captured amount and local rules.

## Alternatives and controls

Pay-per-booking could help seasonal clinics but encourages off-platform completion and disputes over no-shows. Model a voluntary EGP 8 per attended marketplace visit, cap against the chosen plan and exclude staff-created visits. Never combine with a full subscription without explicit opt-in. Evaluate optional transaction fee of 0.5% separately from provider charges only after review of payments, tax and medical advertising rules. Start with neither fee. White-label subscriptions require separate setup fees, DNS ownership proof, security review and a minimum commitment covering support. No paid ranking in the pilot.

Measure active clinics (≥1 completed visit in prior 30 days), paid conversion, cancellations, assisted cost per successful booking, missed visits, tickets per clinic, cohort gross margin, renewal and refund rates. Suppress small cohorts. Reprice or restrict optional consumption when contribution is negative for two consecutive months. Protect patient continuity throughout.
