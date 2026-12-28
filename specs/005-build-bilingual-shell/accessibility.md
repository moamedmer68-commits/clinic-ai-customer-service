# Feature 005 accessibility verification

**2026-12-28** · Branch `feature/005-build-bilingual-shell` · Task T042 (`SC-001`)

Status: **Automated WCAG 2.2 AA and keyboard checks passed locally; manual screen-reader (NVDA, VoiceOver, TalkBack) and disabled-participant trials remain pending human execution.**

## Automated verification completed

| Check | Tool and environment | Locales and viewports | Observed result |
| --- | --- | --- | --- |
| WCAG 2.0/2.1/2.2 A & AA scan | `axe-core` 4.14.1 in Playwright 1.65.1 Chromium (Windows) | `en-EG`, `ar-EG` across patient, public, staff, modal dialog and admin at 360×850 | 0 violations (0 critical, 0 serious, 0 moderate, 0 minor) |
| Keyboard navigation & focus management | `shell-tests/bilingual-shell.spec.ts`, `shell/desk.spec.ts`, `shell/announcements.spec.ts`, `shell/discovery.spec.ts` | `en-EG`, `ar-EG`, 320 px and desktop | Skip link first Tab stop; RTL/LTR mirrored arrow keys in time grid; modal focus containment; Escape restores launching row; removed row restores next logical row or heading; single focused error summary linked via `aria-describedby` |
| 200% zoom & 50% copy expansion | `shell-tests/shell/layout.spec.ts` | `en-EG`, `ar-EG` at 320, 360, 600, 900, 1200, 1440, 1600 px (14 cases) | 0 px horizontal overflow; selection state preserved; touch target ≥ 48 px on primary/language controls |
| Forced colours & reduced motion | `shell-tests/shell/accessibility.spec.ts` | `forcedColors: "active"`, `reducedMotion: "reduce"` | 3 px focus outline preserved (`Highlight`), `aria-pressed="true"` state preserved, animations zeroed |
| Colour contrast | [contrast.md](contrast.md) | All semantic, hover, selected, error, warning, success, focus and disabled pairings | Every text pairing ≥ 6.19:1; UI borders ≥ 4.36:1; focus separator/ring ≥ 6.35:1 |

## Pending manual assistive-technology trials (required to close T042 / SC-001)

Do not mark T042 or SC-001 accepted until real human testers complete and record actual speech output, tool versions, WCAG criteria and any retest results below for both `ar-EG` and `en-EG`.

| Trial | Assistive tech / mode | Locale | Participant / Reviewer | Tool version | Actual speech / observation | Criterion | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| AT-01 | NVDA + Firefox/Edge (Windows) | `ar-EG` | _Pending_ | _Pending_ | _Record patient time choice, language switch, dialog error summary and stale reset announcements_ | WCAG 2.2 AA (1.3.1, 2.4.3, 4.1.2, 4.1.3) | Pending |
| AT-02 | NVDA + Firefox/Edge (Windows) | `en-EG` | _Pending_ | _Pending_ | _Record patient time choice, language switch, dialog error summary and stale reset announcements_ | WCAG 2.2 AA (1.3.1, 2.4.3, 4.1.2, 4.1.3) | Pending |
| AT-03 | VoiceOver (macOS / iOS) | `ar-EG` | _Pending_ | _Pending_ | _Record RTL reading order, rotor landmarks, dialog escape and touch target spacing_ | WCAG 2.2 AA (1.3.2, 2.5.8, 3.1.2) | Pending |
| AT-04 | VoiceOver (macOS / iOS) | `en-EG` | _Pending_ | _Pending_ | _Record LTR reading order, rotor landmarks, dialog escape and touch target spacing_ | WCAG 2.2 AA (1.3.2, 2.5.8, 3.1.2) | Pending |
| AT-05 | TalkBack (Android) | `ar-EG` | _Pending_ | _Pending_ | _Record 320/360 px touch exploration, sticky bottom tabs and virtual keyboard clearance_ | WCAG 2.2 AA (1.4.10, 2.4.11, 2.5.8) | Pending |
| AT-06 | TalkBack (Android) | `en-EG` | _Pending_ | _Pending_ | _Record 320/360 px touch exploration, sticky bottom tabs and virtual keyboard clearance_ | WCAG 2.2 AA (1.4.10, 2.4.11, 2.5.8) | Pending |
| AT-07 | Windows High Contrast + 200% browser zoom + keyboard-only | `ar-EG` & `en-EG` | _Pending_ | _Pending_ | _Record focus visibility, disabled state distinguishability and zero clipped actions_ | WCAG 2.2 AA (1.4.4, 1.4.11, 2.4.11) | Pending |
| AT-08 | Disabled-participant usability walkthrough | `ar-EG` & `en-EG` | _Pending_ | _Pending_ | _Record task completion, confusion points, fixes and retest_ | SC-001 | Pending |
