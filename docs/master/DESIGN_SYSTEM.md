# Visual language and tokens

## Identity proposal

Retain the CareDesk working name subject to clearance. Draw an open square doorway with a short horizontal appointment tick crossing the jamb. Use a single-color mark with a bilingual wordmark, separate accessible brand text and no shield that implies accreditation. Carry the tick into the appointment timeline and current-time line. Pair restrained Nile green with ink type, pale stone backgrounds and a small copper emphasis for the next available time. Use verified, consented doctor portraits framed at eye level or an initials fallback. Mark verification in words with its scope. No stock clinical promises, promotional overlays or fake scarcity.

Use an unboxed page heading, a single action rail and fine rules between comparable rows. Reserve raised surfaces for layers above the page. Give the date, clinic and price visual precedence over ratings. On staff screens lead with the current branch, time and next action.

## Color variables

Ratios are calculations against white for opaque sRGB. Validate every state against its actual surface. Repeat meaning with text, shape and icons.

| Token | HEX | Use and pairing |
|---|---|---|
| action / hover | #00635D / #004B46 | Primary buttons, white text 7.14:1 / 10.02:1 |
| secondary | #194271 | Underlined links and staff navigation, white 10.20:1 |
| accent | #A64618 | Next-time emphasis on white 5.98:1 |
| canvas / surface | #F5F8F8 / #FFFFFF | Page and work area |
| selected / rule | #DFF3EF / #D5E0E1 | Selected fill with action check and outline, decorative separators only |
| ink / muted | #152A32 / #455E67 | Main text 14.90:1 and labels/placeholders 6.89:1 on white |
| boundary | #617881 | Input outlines, 4.65:1 on white. No dense text on tinted backgrounds |
| success | #136436 / #EAF7EF | Receipt and saved indicators, check |
| warning | #774B00 / #FFF2D6 | Expiration or delay, clock |
| error | #A12D26 / #FFF0EF | Field correction and cancellation, alert icon |
| information | #154E86 / #EAF3FF | Help, progress and change notice, information icon |
| focus | #1559B1 | 3px outer outline with 2px white gap, never clipped |

Light theme at launch. Consider dark mode only after validating all chart, calendar, focus and status combinations with users. Prototype canvas #0E2026, surface #162D33, text #F2F8F8, action #7BDAC9 with #0E2026 text. Never invert photos or maps.

## Typography

Trial IBM Plex Sans Arabic for readable UI labels and mixed-weight paragraphs with Inter for Latin and tabular numbers. Compare Cairo for a stronger display voice and Tajawal for compact labels on real Arabic names. Select by measured clipping, numeral differentiation, recognition and download size. Avoid switching family within a single Arabic word. Confirm license and self-host only needed WOFF2 weights with swap and matched fallback metrics. Arabic fallback Tahoma, Arial, sans-serif. Latin fallback Segoe UI, Arial, sans-serif. Use rem based on browser preferences. Pixel equivalents assume 16px root.

| Role | Narrow → wide | Weight | Line-height EN / AR |
|---|---|---|---|
| Landing display | 30 → 44 | 700 | 1.20 / 1.45 |
| H1 screen title | 26 → 34 | 700 | 1.25 / 1.5 |
| H2 section | 22 → 26 | 600 | 1.3 / 1.5 |
| H3 row heading | 18 → 20 | 600 | 1.4 / 1.55 |
| Body and fields | 16 → 16 | 400 | 1.55 / 1.75 |
| Button and price | 16 → 18 | 600 | 1.4 / 1.6 |
| Metadata and dense rows | 14 → 14 | 400 or 600 | 1.5 / 1.7 |

Use fluid heading sizes between 390 and 1200px. No forced uppercase or tracking for Arabic. Keep body columns around 60 Latin characters, test Arabic independently. Use non-wrapping local time units and isolate adjacent punctuation. Let names wrap to full extent at decision points.

## Geometry and behavior

- Spacing in px equivalents 4, 8, 12, 16, 20, 24, 32, 40, 48, 64. Use 8 inside clusters, 16 between fields, 24 between groups, 32 between page sections. Corners 6 for small tags, 10 for controls, 16 for sheets. Circles only for portraits and queue markers.
- Default border 1px. Selected border 2px reserved within dimensions. Shadow for menus 0 4px 16px rgba(21,42,50,.12), dialogs 0 12px 40px rgba(21,42,50,.16). Inline content uses rules. Dialog scrim rgba(14,32,38,.48).
- Icon strokes 1.75, boxes 16 inline, 20 controls, 24 navigation. Patient controls min-height 48, compact workdesk controls 36 with 8 gap and 44 for touch. Rows 52 regular, 40 compact, grow with translation. Mobile bottom rail min-height 64 plus safe area. Header 60 or 72. Sticky summaries may collapse, never cover focus.
- Color and focus feedback immediate, hover 100ms, disclosure 160ms, sheet 220ms ease-out. Animate opacity and transform only. Reduced motion removes translation, shimmer and smooth scroll. No animation for each queue event.

| CSS width | Grid, gutters and maximum | Patient behavior | Staff behavior |
|---|---|---|---|
| 320–359 | 4, 12, fluid | One field per row, two time choices per row if they fit | Single agenda list with actions below row |
| 360–599 | 4, 16, fluid | Bottom navigation, filter sheet, 2–3 times per row | Branch switch above day list, detail screen |
| 600–899 | 8, 20, 840 | Paired fields, inline dates, list-first search | Collapsed rail, optional split detail in landscape |
| 900–1199 | 12, 24, 1140 | Filters 3 columns, results 9 | Compact rail, table and detail drawer |
| 1200–1599 | 12, 24, 1280 patient / 1480 staff | Profile 7 + booking 5 | Rail 224, day board with side pane |
| 1600+ | 12, 32, 1320 patient / 1760 staff | Center bounded content | Additional doctor lanes, preserve line length |

Gutter sizes double as minimum outer margins. Forms cap at 560px, dialogs at 520px. Break at available content width when translation or zoom needs more room. See [components](COMPONENT_LIBRARY.md) and [localization](LOCALIZATION_PLAN.md).
