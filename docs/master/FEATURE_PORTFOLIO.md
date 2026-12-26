# Feature investment register

[Product requirements](PRODUCT_REQUIREMENTS.md) · [Commercial gate](BUSINESS_MODEL.md). X01–X33 are independently testable proposals. The number indicates the owning roadmap phase. P2 options attached to early phases still follow pilot approval, with separate release checks. Phase 13 is a selection gate, not a commitment to build every integration.

Assumed incremental USD per active clinic/month for a small practice at up to 1,200 visits, with roughly 500 delivered notices per enabled channel, 100 voice minutes or 1,000 map loads where relevant. Shared costs are labelled. Exclude build labour, manual moderation, taxes, gateway percentages and negotiated minimums. Validate with local suppliers. Do not sum alternatives. Complexity S ≤2 person-weeks, M 2–5, L 5–12, XL requires separate discovery and budget above 12. Some work is already represented in phase estimates.

|ID and capability|Business value|Patient value|Size|Phase and priority|Dependencies|USD/month|Principal risk|Acceptance evidence|
|---|---|---|---|---|---|---|---|---|
|X01 SMS notifications|Lower missed visits|Works without data|M|10 P2|Consent, sender and receipt adapter|5–45|Shared phone exposure|No appointment detail on lock screen, opt-out stops retry|
|X02 Email reminders|Reduce calls|Searchable visit link|S|10 P2|Verified contact and bounce handling|0–5|Misdirection|One local-time reminder, suppressed after cancellation|
|X03 Web push|Lower delivery spend|Opt-in timely notice|M|10 P2|Device binding and permission|0–5|Shared devices|Revoked device receives nothing|
|X04 WhatsApp Business|Improve response rates|Familiar bilingual channel|L|13 P2|Approved account, templates, webhook and consent|5–60|Channel policy or identity mismatch|Duplicate callbacks create one case, sensitive changes require secure link|
|X05 Voice messages|Reduce typing friction|Send spoken request|L|13 P3|Media scanning, expiry and consent|2–25|Background voices|Delete clip and derivatives, show text alternative|
|X06 Speech-to-text|Reduce transcription time|Review understood words|L|13 P3|Approved transcription and language set|5–60|Wrong name or time|Require edited transcript review before proposing|
|X07 Egyptian Arabic voice assistant|Expand assisted reach|Hands-free navigation|XL|13 P3|STT, approved speech synthesis and voice evaluation|20–150|Dialect and noisy environments|Pass text safety gates on 200 additional voice cases and allow keypad fallback|
|X08 AI phone receptionist|Extend staffed hours|Call without smartphone|XL|13 P3|Telephony, verified caller flow, lawful recording policy|50–350|Identity confusion and cost|No patient history before verification, handoff and manual confirmation tested|
|X09 Smart recommendations|Increase suitable matches|Transparent alternatives|M|9 P2|CAT, SCH, user-selected preferences|0–10|Biased ranking|Explain price, distance or time factors, never infer condition or paid rank|
|X10 Automatic waitlist offers|Fill cancellations|Access earlier slots|M|10 P2|Opt-in range, outbox, live slot|1–20|Offer race|Oldest matching eligible first within published priority, expired offer never commits|
|X11 Live wait estimate|Reduce lobby calls|Plan arrival|M|10 P2|Queue timestamps and baseline sample|0–8|False precision|Show range and freshness, hide below 20 comparable visits or high error|
|X12 Digital queue numbers|Reduce desk interruptions|Private order tracking|M|10 P2|Check-in, atomic numbering|0–5|Public identity leak|One number per arrival, no patient names on display|
|X13 Doctor delay alerts|Reduce complaints|Adjust arrival|S|10 P2|Confirmed delay and consent|1–25|Stale advice|Send once per revision, suppress after completion|
|X14 Google Calendar|Reduce diary conflicts|Fewer last-minute moves|L|13 P3|Scoped consent, busy-only adapter and disconnect|0–15|External edits and drift|Replayed event cannot create a visit, imports yield reviewable blocks|
|X15 Maps and nearby|Increase local discovery|Choose accessible branch|M|5 P2|Reviewed coordinates and map vendor|0–30|Precise location leakage|Permission denial preserves area list, coordinates excluded from logs|
|X16 Insurance directory|Fewer eligibility calls|Filter accepted networks|S|5 P2|Approved branch payer periods|0–5|Outdated terms|Show effective date and avoid coverage guarantees|
|X17 Live insurance integration|Reduce manual checks|Verify benefits earlier|XL|13 P3|Payer agreements, evidence and consent|30–250|False eligibility|Timeout shows unverified status and no promise of coverage|
|X18 Family booking|Increase repeat use|Manage authorised dependents|L|7 P2|Reviewed authority and expiry|1–20|Unauthorised adult access|Revoked authority blocked on next action, no inherited transcript|
|X19 Telemedicine readiness|Preserve expansion path|Clear visit channel|L|13 P3|Consultation type, licence and privacy review|0–40|Clinical scope creep|Remote remains disabled until jurisdiction and separate product approval|
|X20 Online payments|Reduce desk workload|Hosted checkout|L|11 P2|Provider agreement, invoice and signed receipt|0–50 plus fees|Replay or charge mismatch|Only verified amount and reference settle a single invoice|
|X21 Appointment deposits|Reduce no-shows|Clear commitment terms|L|11 P2|Hold, invoice, refund policy|0–15 plus fees|Late success|Expired capacity never reclaimed by callback|
|X22 Refund management|Reduce disputes|Trace money returned|L|11 P2|Captured balance and dual approval|0–30 plus fees|Duplicate reversal|Partial total ≤captured amount with one receipt per reversal|
|X23 Verified reviews|Strengthen trust|Evidence from attendees|M|12 P2|Completed visits, moderation, legal review|2–30|Defamation or privacy|One review per completed visit, remove sensitive content, allow appeal|
|X24 Clinic QR codes|Convert offline referrals|Reach exact branch|S|5 P1|Stable public URL and print preview|0–1|Stale links|Scan opens correct approved page with no private token|
|X25 Custom clinic pages|Improve acquisition|Book from a clinic link|M|5 P1|Public slug and approved facts|0–5|Outdated facts|Suspension hides calls to action immediately|
|X26 Clinic branding|Paid differentiation|Recognise practice|M|12 P2|Approved logo and safe token overrides|0–10|Broken contrast|Reject inaccessible themes and arbitrary scripts|
|X27 White-label service|Enterprise distribution|Consistent partner entry|XL|13 P3|Verified domain, TLS, separated cookies and SSO review|25–200|Tenant confusion|Host mismatch denied and clear underlying service identity|
|X28 Progressive Web App|Increase return visits|Installable shortcut|M|13 P3|Manifest, update strategy, privacy tests|0–10|Stale cached visits|Offline shell contains no personal records, no offline confirmation|
|X29 Native mobile applications|Extend retention|Platform-specific access|XL|13 P3|Versioned API, device security, budget|10–150 shared|Client drift|Old supported client handles expiry and replays correctly|
|X30 Recovery by booking reference|Reduce duplicated support|Resolve uncertain submit|S|6 P0|Scoped key and history|0–3|Guessable references|Only authorised caller retrieves result after lost response|
|X31 Schedule import preview|Lower onboarding errors|Prevent phantom visits|M|4 P1|Reviewed mapping and rejection ledger|0–8|Two identical names|Every ambiguous row quarantined before publish|
|X32 Clinic isolation switch|Reduce incident impact|Keep unrelated visits available|M|4 P0|Feature flag and audit|0–5|Unintended outage|One clinic disabled without stopping another, operator action traceable|
|X33 Credential expiry reminders|Lower verification lapses|Avoid stale listings|M|10 P2|Credential dates and staff ownership|0–8|Missed renewal|Expired data removed from public results even if reminder fails|

Choose the first external channel only after measuring delivery reach, opt-out rate, local sender availability and per-confirmed-visit cost. Pilot one clinic with a manual alternative. For wait estimates compare against actual start time weekly, target median absolute error ≤10 minutes, suppress estimates above threshold. For any connector require sandbox replay, audited credential removal and proof that deletion propagates. X30–33 address specific risks of lost outcomes, name-based imports, global controls and expiring evidence.
