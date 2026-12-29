# Feature 007 discovery design review

Product interface · Guest discovery · 2026-12-28 · Source review of Feature 005 at `f60827e`.

## Composition

Keep the [CareDesk shell tokens](../../frontend/src/ui/tokens.css), [type scale](../../frontend/src/ui/typography.css) and [adaptive grid](../../frontend/src/ui/layout.css). The search form is the first useful content. Result rows use one quiet surface, aligned edges and a consistent order of doctor, specialty, practice and area, visit type, fee and indicative time. The strongest visual cue is the association between a professional and the practice offering the visit. Draw a line between rows, and reserve the action color for the active search or primary continuation. Use an approved portrait only when the source supplies it. Keep the portrait's dimensions stable and use an initials treatment otherwise.

| Surface | Narrow composition | Wide composition and interaction |
| --- | --- | --- |
| G01 home and G03 specialties | One labelled provider or specialty search, governorate then area, Search, and links to browse specialties or clinics. Put explanatory links below the search. | Align query and location fields on the shared grid. Group speciality links under readable headings keyed by taxonomy code. A selected specialty opens G02. |
| G02 results | Put filter and sort controls below the search heading. Open Feature 005 `Drawer` for secondary filters. Result name is a link, with a separate Compare action and visible practice association. A labelled Load more control retains position. | Use a four-column facet panel and eight columns for results from 900px. Active values and sort stay visible. Any existing date constraint with failed availability gets an explicit return to directory-only control that preserves the rest of the search. |
| G05 doctor | Read identity, approved specialty and qualification, branch, service and the associated fee in that order. Name, branch and fee wrap independently. | Set portrait and identity beside a service panel on the twelve-column grid. Changing branch resets the old service, price and indicative time in one update. The selected service context remains visible when results are unavailable. |
| G06 comparison | Use one definition list per selection, with each fee adjacent to service type and currency. Use the same attribute order on each list. | Use two or three columns with aligned labels and tabular numbers. Display incomparable services or missing fees explicitly, and keep namesakes distinct by branch and specialty. Removing a choice focuses the remaining choice or the comparison heading. |
| G07 public clinic | Start with clinic name and branch, then approved contact, branch address, offerings and doctors. Give the printed QR a visible canonical address. | Place the selected branch summary beside the roster. Print the canonical URL and code without app navigation. A withdrawn link opens an unavailable state with a Search doctors link and no private details. |

The grid uses four columns below 600px, eight from 600px and twelve from 900px. Align each surface to one inline-start edge. Account for content growth from 360px through 1600px using logical sizing and grid placement, with 320px established as the reflow baseline. Avoid large sticky regions on handhelds. If actions stick, include safe-area padding and verify the virtual keyboard leaves the focus target visible.

## Feature 005 reuse and checks

| Source finding | Decision for discovery |
| --- | --- |
| `frontend/src/ui/navigation/Shell.tsx:13` provides a skip link. The audience controls at line 19 switch fixture views. | Reuse the shell layout and skip-link pattern. Real navigation uses anchors, including provider and clinic destinations. Drawers and filter changes use buttons. Focus the destination heading for new navigation and the remembered result for Back. |
| `frontend/src/ui/controls/Inputs.tsx:78` binds visible labels, hints and errors. `Select` forwards native props at line 138. | Use native controls with a stable `name`, visible label and explicit localized description. Group filters with a fieldset and legend. Enter submits, paste works and invalid bounds focus the first field with an inline correction. Search box uses `dir="auto"` to follow mixed input. |
| `frontend/src/ui/overlays/Dialog.tsx:35` opens a modal dialog. Lines 40–44 restore focus or accept a fallback, and `frontend/src/ui/overlays/dialog.css:7` contains overscroll. | Give the drawer a translated title and close label. Open at the heading or first control by keyboard, dismiss with Escape and return to the Filters trigger. A refreshed list gives a connected logical fallback. Validate focus on the actual browser and viewport. |
| `frontend/src/ui/feedback/States.tsx:43` exposes a polite atomic region. The skeleton is hidden from assistive technology at line 35. | Keep one stable announcement region for the finished search or removal. Give results `aria-busy` while replacing a page. Render purely visual feedback with `announce={false}` when that status is already announced. Errors identify recovery. |
| `frontend/src/ui/locale/LocaleProvider.tsx:29` updates document language and direction. `frontend/src/ui/locale/format.ts:3` fixes its time helpers to `Africa/Cairo`. Line 31 formats EGP minor amounts. | Switch `ar-EG`/RTL and `en-EG`/LTR without losing branch or comparison references. Keep filter keys and identity stable across locale, refetch the locale-bound cursor and prevent old responses from repainting the new view. Isolate mixed names, numbers and URLs with `<bdi>` and label foreign-language names where known. Use the shared EGP and number helpers. Any displayed time uses the verified branch zone, with the shell helpers usable when that zone is Cairo. |
| `frontend/src/ui/tokens.css:46` sets a `3rem` public target. Line 66 defines a visible focus outline and forced-colors treatment follows. | Keep 48px public controls on phones. Check focus with the drawer, resized text and any sticky region. Use Feature 005 motion durations only for interaction feedback and retain the reduced-motion rule. |

Static contrast measured directly from the current token pairs is 14.90:1 for ink on surface, 6.45:1 for muted on canvas, 7.14:1 for white on action, and 6.78:1 for focus on surface. These values apply to these token pairs. Composite states, focus placement and conformance need rendered checks.

## Recovery and bilingual copy proposals

| Trigger | English | Egyptian Arabic draft | Recovery |
| --- | --- | --- | --- |
| No eligible matches | No doctors match these filters | مفيش دكاترة مطابقين للفلاتر دي | Keep the controls and offer one specific relaxation, such as clearing the area. |
| SCH unavailable with date selected | Date filtering is unavailable | فلترة البحث بالتاريخ مش متاحة دلوقتي | Offer “Search without a date” / “ابحث من غير تاريخ”. Only that action removes the date. |
| Effective fee absent from an approved comparison | Fee unavailable | سعر الكشف غير متاح | Omit that amount from numeric comparisons. Keep the service label and available verified context. |
| Suspended or missing clinic URL | This clinic page is unavailable | صفحة العيادة مش متاحة | Return to “Search doctors” / “ابحث عن دكتور”. Use the same recovery for both conditions. |

Arabic copy awaits native review. Test Arabic-Indic, Eastern Arabic-Indic and Latin digits on fee input and mixed-script searches using the draft review cases. Preserve meaningful copy at 200% zoom and verify reflow at 320 CSS pixels. Store or log only the approved form of public navigation state. Persist no raw personal search text in local storage or logs. Retain filter and scroll context on Back and locale change without sharing sensitive input or an expired cursor.

## Skill review and remaining evidence

- `ui-ux-pro-max` local searches included `healthcare provider directory accessible search` (design system), `healthcare bilingual search` (RTL product), `Accessible Ethical` (full RTL style), `focus not obscured`, `status messages aria-live`, `Arabic readable typography` and `stable keys focus search list` (React). Kept the semantic contrast, focus and announcement advice, and stable keys by immutable offering reference. The general generated healthcare recipe produced testimonials, neumorphism and alternate fonts. These are outside the CAT scope and the approved CareDesk system.
- `frontend-design` informed the search-first hierarchy, the repeated practice association and compact branch/fee composition. The 005 IBM Plex Sans Arabic with longer Arabic leading and the Latin Inter/system stack form one hierarchy. Headings and copy explain the next step in plain sentence case.
- `design-taste-frontend` 2.5.1 informed consistent aligned edges, one card and spacing family, compact CTA hierarchy and keyboard and narrow-layout checks. The shared product UI is the content. Landing-page generators, motion scenes and promotional photos do not apply to the existing application.
- `web-design-guidelines` informed the file-level checks above for semantics, accessible names, focus, error recovery, local formatting, layout and reduced motion. Recheck CAT source when it exists. [Vercel Web Interface Guidelines, fetched 2026-12-28](https://raw.githubusercontent.com/vercel-labs/web-interface-guidelines/main/command.md).

## Rendered browser verification (2026-12-29)

- **T006 & T022 automated verification passed** on both **Microsoft Edge** (`7/7 passed`, 7.1s) and **Chromium 1254** (`7/7 passed`, 6.3s) via `frontend/playwright.discovery.config.ts` with `VITE_PROVIDER_DISCOVERY_ENABLED=1` and `0` `axe-core` WCAG 2.2 AA violations across all specs.
- Verified widths `320`, `360`, `600`, `900`, `1200`, `1440`, and `1600` CSS pixels in both `en-EG` (LTR) and `ar-EG` (RTL) with `scrollWidth <= viewportWidth`, forced-colors + `reducedMotion: "reduce"` + `200%` text size at `680px`, skip-to-content focus, modal filter drawer focus return on `Escape` and apply, and print media hiding interactive buttons while keeping the scannable canonical QR code (`jsQR` decoded verbatim).
- Visually inspected synthetic screenshots captured in gitignored `frontend/test-results/discovery/`:
  - `search-ar-EG-360.png`: RTL 360px guest search with mixed Arabic-Indic digits (`سارة ٢`), governorate/area filters, namesake distinction (`فرع الشرق` vs `فرع الغرب`), localized EGP (`١٧٥ ج.م.`), and explicit missing-fee copy (`سعر الكشف غير متاح`).
  - `compare-en-EG-1280.png`: LTR 1280px side-by-side namesake comparison with aligned edges and explicit incompatible/unknown-fee banner.
  - `clinic-en-EG-1280.png`: LTR 1280px public clinic page with approved branch selector, canonical QR code, and offering list.
  - `clinic-unavailable-ar-EG-360.png`: RTL 360px suspended/unavailable clinic recovery showing zero private details, zero booking buttons, and a clear `ابحث عن دكتور` recovery link.
- **Still open for human review (`T024` / `SC-003`):** Manual assistive technology walkthroughs (screen reader) and native Egyptian Arabic copy sign-offs remain open in `specs/007-discover-providers/review.md`.
