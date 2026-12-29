# Feature 005 contrast verification

**2026-12-28** · Branch `feature/005-build-bilingual-shell` · Task T011 (`SC-001`)

Computed WCAG 2.2 sRGB contrast ratios for every foreground/background, border, focus and status pairing defined in [tokens.css](../../frontend/src/ui/tokens.css), [inputs.css](../../frontend/src/ui/controls/inputs.css), [states.css](../../frontend/src/ui/feedback/states.css) and [gallery.css](../../frontend/src/ui/fixtures/gallery.css), verified against computed styles captured in the mounted gallery (`frontend/test-results/005-review/states.json`) and automated `axe-core` WCAG 2.2 AA scans (`frontend/shell-tests/shell/accessibility.spec.ts`).

## Verified token pairings

| Surface and state | Foreground / indicator | Background | Ratio | Threshold | Result |
| --- | --- | --- | ---: | --- | --- |
| Primary action rest (`--cd-on-action` / `--cd-action`) | `#ffffff` | `#00635d` | 7.14:1 | ≥ 4.5:1 (AA text) | Pass |
| Primary action hover (`--cd-on-action` / `--cd-action-hover`) | `#ffffff` | `#004b46` | 10.02:1 | ≥ 4.5:1 (AA text) | Pass |
| Secondary / quiet text on surface (`--cd-secondary` / `--cd-surface`) | `#194271` | `#ffffff` | 10.20:1 | ≥ 4.5:1 (AA text) | Pass |
| Secondary / quiet hover on selected (`--cd-secondary` / `--cd-selected`) | `#194271` | `#dff3ef` | 8.84:1 | ≥ 4.5:1 (AA text) | Pass |
| Selected nav / slot text (`--cd-action-hover` / `--cd-selected`) | `#004b46` | `#dff3ef` | 8.69:1 | ≥ 4.5:1 (AA text) | Pass |
| Pressed button text (`--cd-action` / `--cd-selected`) | `#00635d` | `#dff3ef` | 6.19:1 | ≥ 4.5:1 (AA text) | Pass |
| Selected border on surface (`--cd-action` / `--cd-surface`) | `#00635d` | `#ffffff` | 7.14:1 | ≥ 3.0:1 (non-text) | Pass |
| Danger action rest (`--cd-on-action` / `--cd-error`) | `#ffffff` | `#a12d26` | 7.19:1 | ≥ 4.5:1 (AA text) | Pass |
| Danger action hover (`--cd-error` / `--cd-error-fill`) | `#a12d26` | `#fff0ef` | 6.50:1 | ≥ 4.5:1 (AA text) | Pass |
| Disabled control text (`--cd-muted` / `--cd-canvas`) | `#455e67` | `#f5f8f8` | 6.45:1 | ≥ 4.5:1 (explicit) | Pass |
| Disabled / input border on canvas (`--cd-boundary` / `--cd-canvas`) | `#617881` | `#f5f8f8` | 4.36:1 | ≥ 3.0:1 (non-text) | Pass |
| Input border on surface (`--cd-boundary` / `--cd-surface`) | `#617881` | `#ffffff` | 4.65:1 | ≥ 3.0:1 (non-text) | Pass |
| Primary body text on surface (`--cd-ink` / `--cd-surface`) | `#152a32` | `#ffffff` | 14.90:1 | ≥ 4.5:1 (AA text) | Pass |
| Primary body text on canvas (`--cd-ink` / `--cd-canvas`) | `#152a32` | `#f5f8f8` | 13.96:1 | ≥ 4.5:1 (AA text) | Pass |
| Muted text on surface (`--cd-muted` / `--cd-surface`) | `#455e67` | `#ffffff` | 6.89:1 | ≥ 4.5:1 (AA text) | Pass |
| Accent indicator on surface (`--cd-accent` / `--cd-surface`) | `#a64618` | `#ffffff` | 5.98:1 | ≥ 3.0:1 (non-text) | Pass |
| Error text / banner (`--cd-error` / `--cd-error-fill`) | `#a12d26` | `#fff0ef` | 6.50:1 | ≥ 4.5:1 (AA text) | Pass |
| Error summary link on surface (`--cd-error` / `--cd-surface`) | `#a12d26` | `#ffffff` | 7.19:1 | ≥ 4.5:1 (AA text) | Pass |
| Success banner (`--cd-success` / `--cd-success-fill`) | `#136436` | `#eaf7ef` | 6.56:1 | ≥ 4.5:1 (AA text) | Pass |
| Warning banner (`--cd-warning` / `--cd-warning-fill`) | `#774b00` | `#fff2d6` | 6.78:1 | ≥ 4.5:1 (AA text) | Pass |
| Info banner (`--cd-info` / `--cd-info-fill`) | `#154e86` | `#eaf3ff` | 7.61:1 | ≥ 4.5:1 (AA text) | Pass |
| Focus ring vs white gap (`--cd-focus` / `--cd-focus-gap`) | `#1559b1` | `#ffffff` | 6.78:1 | ≥ 3.0:1 (2.4.11/1.4.11) | Pass |
| Focus ring vs canvas (`--cd-focus` / `--cd-canvas`) | `#1559b1` | `#f5f8f8` | 6.35:1 | ≥ 3.0:1 (2.4.11/1.4.11) | Pass |
| White focus separator vs primary fill (`--cd-focus-gap` / `--cd-action`) | `#ffffff` | `#00635d` | 7.14:1 | ≥ 3.0:1 (outer ring) | Pass |
| Decorative rule on surface (`--cd-rule` / `--cd-surface`) | `#d5e0e1` | `#ffffff` | 1.35:1 | Decorative separator only | Restricted |

## Notes and forced-colours checks

- Blue focus (`#1559b1`) directly adjacent to Nile green (`#00635d`) would only be 1.05:1; every focusable control uses a 2 px `#ffffff` separator (`box-shadow: 0 0 0 2px var(--cd-focus-gap)`) and a 3 px `#1559b1` outline offset by 2 px so the focus boundary exceeds 6.35:1 on every light surface and 7.14:1 against primary action fills.
- Disabled buttons use explicit high-contrast tokens (`#455e67` ink on `#f5f8f8` canvas with `#617881` border, `opacity: 1`) rather than faded alpha opacity.
- Under `@media (forced-colors: active)`, borders fall back to `ButtonText`, active/selected borders and focus outlines map to `Highlight`, invalid fields use a 2 px dashed border, and brand mark inversion follows color scheme. Automated verification in `frontend/shell-tests/shell/accessibility.spec.ts` confirmed zero WCAG 2.2 AA violations across both locales (`en-EG`, `ar-EG`) and all four audience views plus modal dialog.
