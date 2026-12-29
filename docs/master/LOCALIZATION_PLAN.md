# Arabic and English delivery

**Scope.** All public, patient, clinical operations, account, finance and platform screens plus validation, communications, receipts, accessible names, printable pages, exported headings and empty/error states. Country, language and clinic time zone are independent settings. Egypt defaults are proposals for testing.

## Rules

1. First visit uses explicit locale choice, then saved preference, supported browser locale and finally Arabic in Egypt. Use the same screen URLs in both languages. Remember locale locally without patient or clinic data. Resolve signed-in preference with user override. Update document lang, dir, title and page text as one operation. Keep focused field, selection, non-secret drafts, displayed appointment and scroll. Never resend a message or renew an expiring action when switching.
2. Use ar-EG and en-EG display locales. Apply RTL at the root for Arabic and LTR for English. Logical padding, borders and alignment follow document direction. Mirror navigation arrows, the sequence of day columns, stepper and side pane. Keep logos, clocks, numeric fragments, phone, email, IDs, maps, play icons and chart time axis in their intended order. Isolate inserted names and references with bdi and allow message direction to follow author text. See [W3C direction guidance](https://www.w3.org/International/questions/qa-html-dir).
3. Translate keys by feature and intent. Include plural categories for Arabic zero, one, two, few, many and other. Give reviewers variables, context and screenshot. No fragment concatenation. API codes map to safe messages, unknown failures to a localized generic error with non-sensitive support reference. Governance team supplies both labels for locations and specialties. User-provided profiles may show original language with a language indicator. Require reviewed policy wording before booking in that locale.
4. Preserve original doctor spellings and titles. Search a separate normalized index for optional diacritics, alef variants, spacing, transliteration and curated aliases. Show specialty, branch and area for collisions. Require explicit selection by immutable ID. Never combine profiles because both match “محمد علي”.
5. Parse Arabic-Indic and Latin digits for phones, dates and money. Accept national mobile or international format such as `01X XXXX XXXX` or `+20 1X XXXX XXXX`. Use country-aware validation, convert valid contacts to E.164 server-side and retain a masked display. Branch landlines require area-aware validation. Never silently interpret a different country.
6. Use the selected branch zone, initially Africa/Cairo. Use Gregorian dates with day name, spelled month, year and explicit time period. Show local confirmation time, zone and offset when ambiguous. Test transitions in time-zone data. Resolve “بكرة بعد الضهر” via a branch-local date and choices, then echo absolute values. A mixed-zone device must show that the time belongs to the branch.
7. Format integer minor units using currency metadata and Intl.NumberFormat. For 35000 minor units show an equivalent of “350.00 EGP” or “٣٥٠٫٠٠ ج.م.”, with localized spacing and isolation. Label total, deposit, balance, follow-up and refund separately. Exports include unambiguous currency code and timestamp with offset.

## Copy specimens

Use clear standard Arabic in legal and payment steps and concise Egyptian Arabic in conversational support. Seek native review for clarity, tone and accessibility.

| Situation | Arabic | English |
|---|---|---|
| Search | ابحث باسم الطبيب أو التخصص | Find a doctor or specialty |
| Missing phone | أدخل رقم موبايل مصري صحيحًا يبدأ بـ 01 أو اختر رمز الدولة. | Enter a valid Egyptian mobile number starting with 01 or choose a country code. |
| Ambiguity | تقصد أنهي فرع، الدقي ولا المعادي؟ | Which branch do you mean, Dokki or Maadi? |
| Review | راجع الموعد والسعر قبل التأكيد | Review the time and fee before confirming |
| Lost slot | الموعد ده مبقاش متاح. اختار وقت تاني. | This slot is no longer available. Choose another time. |
| Unknown outcome | بنتأكد من حالة الحجز. ما تحجزش تاني دلوقتي. | Checking your booking. Please wait before trying again. |
| AI outage | المساعد مش متاح حاليًا. تقدر تحجز بنفسك. | The assistant is unavailable. You can book directly. |
| Handoff | تحب أبعت طلب لموظف الاستقبال؟ | Would you like me to send a request to reception? |
| Session ended | انتهت الجلسة. سجّل الدخول لمراجعة مواعيدك. | Your session ended. Sign in to review your appointments. |

**Gate.** Check key parity and placeholders in CI. Exercise all major flows twice with Arabic/English switches mid-step, 50% text expansion, mixed scripts, browser back, PDF/print, expired verification and unknown codes. Require no missing keys, broken digits, reversed phone numbers, lost choices, duplicate writes or unreviewed high-risk copy.
