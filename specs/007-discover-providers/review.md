# Feature 007 independent review protocol (`T024` / `SC-003`)

**Status:** **OPEN** — awaiting independent human bilingual walkthroughs and signatures. Do not mark `T024` complete until real human reviewers inspect the live local preview and record their findings below.

## Required walkthroughs

1. **Bilingual guest search & namesake comparison (`ar-EG` RTL and `en-EG` LTR):**
   - Search using mixed Arabic/English text and Arabic-Indic digits (`سارة ٢`), verify distinct practice/service references for namesake doctors, compare compatible vs missing fees, switch locale mid-flow, and verify Back restores query and keyboard focus without leaking raw queries in URLs or logs.
2. **Unavailable date filter recovery:**
   - Open a URL containing a date parameter while live Feature 008 availability is offline, confirm explicit localized explanation (`Date filtering is unavailable` / `فلترة البحث بالتاريخ مش متاحة دلوقتي`), zero stale results, and deliberate recovery via `Search without a date` / `ابحث من غير تاريخ`.
3. **Printed clinic QR link & post-suspension recovery:**
   - Open an approved clinic page, verify print view and canonical QR code, then withdraw/suspend the clinic and rescan the link in both languages; confirm zero private contact, credential, foreign clinic detail, or booking button appears, and that a new doctor search remains available.
4. **Manual assistive technology & native Egyptian Arabic review:**
   - Review Egyptian Arabic phrasing (`ar-EG`) for natural clarity and test keyboard + screen-reader announcements on results, filter drawer, comparison removal, and unavailable states.

## Sign-off ledger

| Reviewer | Role / Locale | Walkthroughs Completed | Verdict | Date |
| --- | --- | --- | --- | --- |
| _Pending Reviewer 1_ | Independent authorized reviewer (`en-EG` / `ar-EG`) | Pending | Open | — |
| _Pending Reviewer 2_ | Independent native Egyptian Arabic reviewer (`ar-EG`) | Pending | Open | — |
