# Feature 005 independent review protocol

**2026-12-28** · Branch `feature/005-build-bilingual-shell` · Task T043 (`SC-003`)

Status: **Prepared for two independent reviewers (including one native Arabic reviewer). Actual human walkthroughs and sign-off remain pending.**

## Exercise setup

Launch the offline synthetic gallery locally with no backend API bound:

```powershell
Push-Location frontend
$env:VITE_CAREDESK_SHELL_GALLERY = '1'
npm run shell:dev
Pop-Location
```

Open `http://127.0.0.1:5175/?lang=ar-EG` (and `http://127.0.0.1:5175/?view=staff&lang=ar-EG` for desk/stale checks). Confirm in DevTools Network tab that zero requests leave `127.0.0.1:5175` and zero `/api/*` or `/staff/*` calls occur.

## Required walkthrough tasks

1. **Bilingual appointment review (`FR-001`, `US1`)**
   - At 320 px width in `ar-EG`, choose `٩:٣٠ ص`, confirm the full Cairo date, clinic/branch, fee (`٤٥٠ ج.م.`) and hold expiry (`٨:١٢ ص`) read naturally in Egyptian Arabic, then switch to `en-EG` and back to `ar-EG`.
   - Confirm zero submissions were triggered, focus remained on the toggle, and the selection did not drift.
   - Trigger `انتهت مهلة الاتصال` (Timeout) or `شروط جديدة` (Changed terms) in Sample controls and explain how the user distinguishes pending, unknown, updated terms and verified receipt without duplicate confirmation.
2. **Keyboard desk recovery (`FR-002`, `US2`)**
   - In Reception (`/?view=staff`), open a visit row using only Tab/Enter, submit an empty note to trigger the focused linked error summary, jump to the note field, then press Escape to return to the launching row.
   - Open a row and activate `Remove sample row` to confirm focus lands safely on the next visible logical row.
3. **Stale response and denied access (`FR-003`, `FR-007`, `US3`)**
   - Trigger `Delay response` on Branch A, immediately switch to Branch B, and verify that Branch A's patient names (`Salma Adel` / `سلمى عادل`) never reappear on Branch B.
   - Trigger `Withdraw access` (`denied` / `not_found`) and `Expire session` (`unauthorized`) and verify old private content disappears before paint and no other patient or clinic details are disclosed.

## Reviewer sign-off record

| Reviewer | Role / language | Review walkthrough explanation (actual) | Stale/denied recovery explanation (actual) | Findings / fixes | Date & sign-off |
| --- | --- | --- | --- | --- | --- |
| Reviewer 1 | Native Arabic reviewer (independent) | _Pending_ | _Pending_ | _Pending_ | _Pending_ |
| Reviewer 2 | Independent UX / engineering reviewer | _Pending_ | _Pending_ | _Pending_ | _Pending_ |
