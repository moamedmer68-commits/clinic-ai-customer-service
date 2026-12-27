# Feature 005 design review

**2026-12-28** · Preflight observations on the existing frontend and proposed gallery. Review of rendered gallery components follows T001.

## Visual hierarchy and navigation

- **frontend-design** · The patient sample should open on the current choice. Give the full date, branch and fee the strongest reading order immediately above the confirmation action. Start the desk sample with workplace and shift, followed by the next agenda action. Use an unboxed heading for both. The doorway and appointment tick give the mark and time row a shared visual detail.
- **design-taste-frontend** · Inspected the existing page in Edge at 320, 900 and 1440 px. The desktop form mirrors with its arrow, the mobile flow remains a single column, and email stays readable in RTL. At 320 px the English brand subtitle wraps into tiny uppercase lines and the recovery action is much smaller than the primary action. At 900 px the two halves still compete for width. The shared gallery layout should use a compact lockup and a full-size recovery action. Use the additional width for appointment details or the agenda.
- **ui-ux-pro-max** · Ran the installed `.agents` search for `healthcare clinic appointment bilingual` (design system), `healthcare Arabic RTL` (product), `editorial minimal clinical` (style), `Arabic bilingual typography` (typography), `focus not obscured keyboard` and `error summary validation` (UX), and `accessible form dialog focus` (React). The healthcare profile suggests blue/green and visible focus but assumes partial RTL and recommends soft shadows. The minimalist result supports a fully mirrored grid with high-contrast controls and limited elevation. Adopt the project palette and existing responsive grid. Use one focus destination for error summaries and link inline corrections with `aria-describedby`. The React result targets 19.x, so retain compatible focus and semantic-query ideas and keep React 18 state for pending submission.
- **codebase-design** · The current portal has `App.tsx` coordinating API calls and transient state, `AuthView` and `PortalView` rendering existing flows, and `i18n.ts` projecting copy and typed errors. Let a fixture-state module own scoped reads, selection, review and outcomes. Its public intent sequence should demonstrate select, confirm once, then explicit status lookup after uncertainty. A language remap changes display and keeps the review binding. Controls receive a label, current state and callback. They need no authority generation or retry semantics. Keep one in-memory fixture path and test the public outcomes through it with delayed success and error cases.

## Palette and typography checks

Measured opaque sRGB ratios from the proposed hex values. Verify actual pairings in the mounted gallery including hovered, selected, disabled and focus states under T011.

| Pairing | Ratio |
| --- | ---: |
| White / primary, white / hover | 7.14, 10.02 |
| Secondary / white, accent / white | 10.20, 5.98 |
| Main text / white, muted text / canvas | 14.90, 6.45 |
| Input boundary / white, decorative rule / white | 4.65, 1.35 |
| Focus / white, focus / canvas | 6.78, 6.35 |
| Primary / selected, error / error fill | 6.19, 6.50 |
| Success / success fill, warning / warning fill | 6.56, 6.78 |

Use the decorative rule only as a separator. Blue focus against teal alone is 1.05:1. Use the specified white separator and outer blue ring, and verify rings remain visible beyond control and overlay boundaries.

The product design proposes **IBM Plex Sans Arabic** for Arabic UI and **Inter** for Latin and tabular numbers. Cairo supplies a more pronounced display option and ships a variable family. Tajawal supplies a compact candidate for Arabic labels. All four distributions include SIL Open Font License terms. The sample should compare actual 14/16/26 px equivalents with diacritics, long synthetic names and mixed dates and IDs at 320 and 900 px. Record weight/subset byte counts and fallback shifts at T012 before selecting local WOFF2 files. The current portal uses Tahoma for Arabic and Segoe UI for English. No candidate was installed during the baseline run. [IBM Plex Sans Arabic](https://github.com/google/fonts/blob/main/ofl/ibmplexsansarabic/OFL.txt), [Cairo](https://github.com/google/fonts/blob/main/ofl/cairo/OFL.txt), [Tajawal](https://github.com/google/fonts/blob/main/ofl/tajawal/OFL.txt), [Inter](https://github.com/google/fonts/blob/main/ofl/inter/OFL.txt).

## Interaction guidance and inspection

- **modern-web-guidance** · Retrieved `dialog`, `forms`, `accessible-error-announcement`, `css-layout`, `form-factor-adaptation` and `accessibility`. Use native `showModal()` to provide an inert background, named dialog and keyboard containment. Verify native focus return, add the specified next-row or list-heading fallback when the invoker disappears, and handle the cancel event for draft-loss confirmation. Prefer a focused linked error summary for synthetic validation and update field errors and their accessibility relationships together after interaction. Use logical properties and shrinkable flex/grid items for mixed strings. Give the scroll container padding for the measured sticky-bar height plus safe area. Test that the ring remains visible above the mobile rail. These decisions are preflight proposals awaiting implementation.
- **web-design-guidelines** · Retrieved the source on 2026-12-28 and applied the language, focus, target and form-feedback checks to the current login during preflight. `frontend/index.html:8` and `frontend/src/App.tsx:69` leave the title English when the root language and direction switch. `frontend/src/styles.css:87` produces a 38 px language switch, below the patient target in the feature contract. `frontend/src/components/AuthView.tsx:188` announces a general error with an alert. The fixture needs a focused, linked validation summary with localized field corrections. Proposed fixes belong in the new shell. [Web Interface Guidelines](https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/command.md).
- **computer-use:computer-use** · The lead attempted browser and native inspection. The browser host was unavailable and no controllable app or native pipe was exposed. Playwright with the installed Edge rendered the local legacy login instead. T047 still needs the gallery interaction review with an available surface.

## Rendered baseline

Playwright 1.65.1 with Edge 159.0.4402.78 exercised 320, 360, 600, 900, 1200, 1440 and 1600 px independently in English and Arabic. All 14 document measurements reported zero horizontal overflow. Root language and direction switched. The page title stayed English. The first four keyboard stops reached brand, language, sign-in and create-account controls, with a visible outline on each. All test requests stayed on loopback and API routes were guarded. Desktop, intermediate and mobile screenshots are local artifacts under `frontend/test-results/baseline-005/`. The six files are named `en-320.png`, `ar-320.png`, `en-900.png`, `ar-900.png`, `en-1440.png` and `ar-1440.png`.

Gallery screenshots, state scans, actual 200% text enlargement, 50% copy expansion, native Arabic comprehension, assistive technology review and SC-004 measurements remain pending.
