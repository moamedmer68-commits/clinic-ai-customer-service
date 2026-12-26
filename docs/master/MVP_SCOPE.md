# Pilot release contract

The smallest useful release lets an Egyptian practice publish verified doctors, accept direct bookings in Arabic and English and run a real shift. [Delivery sequence](IMPLEMENTATION_ROADMAP.md) and [readiness](DEVOPS_PLAN.md) govern all cohorts.

|Must ship|Demonstration|Excluded until separate gate|
|---|---|---|
|P0 tenant and identity|One actor holds different roles in A and B, sees only assigned branches, loses access immediately|Federation and unrestricted impersonation|
|P0 safe inventory|One global doctor across clinics, no overlap, move rollback, emergency closure, approved prices|Recurring patient series, overbooking|
|P0 interface and operations|Mobile RTL/LTR, keyboard desk, restore drill, no AI credentials required|Dark theme, native clients|
|P1 provider supply|Invited doctor, reviewed credentials, clinic approval, branch, service and fee, basic links|Automated verification and white labelling|
|P1 patient conversion|Guest search and basic compare → profile → choose service and time → sign in or register → review → confirm → manage upcoming and past visits|Dependents, favorites, reviews, online deposits and proximity permissions|
|P1 daily work|Calls and walk-ins with provisional records, agenda, check-in, no-show, receipt, closing total, privacy and support case, simple confirmation in account|Automated reminders, live ETA and complex ledger|
|P1 governance|Minimum admin approvals, suspension, incident flags, audit, data rights and named support|Advanced reports and self-serve billing|

**Entry cohort** — one staffed practice, two branches, at least one doctor shared with a second authorised test tenant. Start with synthetic cross-clinic rehearsal. Pilot fees paid at reception in EGP, no platform payment custody. Direct registration remains automatic. Require a signed-in patient to submit online. No guest booking by patient identifier. Patients can retrieve confirmation in their account even if delivery fails.

**Measure** unique eligible sessions reaching results, selecting a slot, starting review and receiving a committed ID. Deduplicate retries and exclude test traffic. Seek ≥70% review-to-confirmation among available, authenticated selections, report lost-slot rate separately and also publish raw completion including lost slots. Report by language and device only above privacy thresholds. Require ≥90% unassisted bilingual test completion before exposure. Any double booking, tenant leak or false receipt stops expansion regardless of conversion.

**AI decision** — preserve existing assistant use on its isolated legacy scope pending approvals. New tenants begin with direct booking. Offer a separately gated phase 9 beta if the pilot needs AI. Add 7–12 person-weeks plus renewed release checks. Never connect legacy global tools to multi-tenant production. No diagnosis, prescribing, clinical record system or emergency triage service.
