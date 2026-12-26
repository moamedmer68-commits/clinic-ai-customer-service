# Required design and review skills for 005

Inventory on 2026-12-26. Recheck availability at implementation. Read each applicable SKILL.md before the associated work and record its use in the feature's design review. The [design system](../../docs/master/DESIGN_SYSTEM.md), [component library](../../docs/master/COMPONENT_LIBRARY.md), [localisation plan](../../docs/master/LOCALIZATION_PLAN.md), [accessibility plan](../../docs/master/ACCESSIBILITY_PLAN.md) and the [constitution candidate](../../.specify/memory/constitution.md) govern decisions. Keep the existing React 18 and Vite stack. A generic generated layout cannot satisfy this review.

|Available skill|Required use|Evidence|
|---|---|---|
|`ui-ux-pro-max`|At T046 use the local search script for a clinic design system comparison, RTL product/style searches, React, typography and separate UX searches for keyboard focus and error feedback. Review applicability before T010–017.|Record queries, useful results, Arabic font trials, contrast and target-size checks against project tokens. Prefer the installed .agents copy with its colocated scripts.|
|`frontend-design`|T002–003 and T009–013. Plan and critique hierarchy and typography for patient review and staff work. Prioritise date, branch and fee for patients, current workplace and next action for staff.|Annotated bilingual samples and reasons for visual choices.|
|`design-taste-frontend`|T003, T013 and T047. Apply its existing-project visual consistency and responsive critique to real fixture controls at narrow, intermediate and wide widths.|Compare density, spacing, wrapping, focus and visual order in paired screenshots. Exclude marketing templates, remote media and decorative motion.|
|`modern-web-guidance`|T046 before implementation. Search and retrieve guidance for forms, dialog focus, logical layout, accessibility and browser fallbacks. Apply it to T017–019 and T022–032.|Guide IDs, browser support, fallback decisions and verified keyboard behaviour.|
|`codebase-design`|T003, T016–019 and T037. Keep primitives independent of authority, retry and network decisions. Test the public event interface and isolate fixture state ownership.|Component responsibilities, event examples and contract tests.|
|`web-design-guidelines`|T047. Retrieve the current Web Interface Guidelines as directed by the skill and review changed UI files for semantics, interaction, text, forms and visual accessibility.|Dated source, file and line findings, corrections and retest.|
|`computer-use:computer-use`|T047. Inspect the local synthetic gallery via the available browser or desktop controls. Rehearse locale switch, keyboard dismissal and delayed responses.|Record viewport, locale, focus path and observed differences. Keep human assistive technology trials separate.|

Record skill source/version where available, application, decisions, conflicts and evidence. Fetch external guidance separately from offline gallery runs without sending project data. Mark unavailable guidance or checks as gaps and resolve before signing off. Never substitute automated or visual inspection for native-language and disability review.

## Capability boundaries

- The repository agent directories contain Spec Kit workflows. The design skills above come from the local Codex and agent skill roots and the Computer Use plugin. Duplicate installations count once. Other agent profiles include Vercel React and composition references, outside the active Codex skill catalogue. No dependency on those profiles.
- Computer Use, Node REPL and Codex workspace tools are available in this session. No dedicated Playwright, Figma or visual regression MCP tool was exposed. Browser checks and screenshot comparisons use the project's pinned `@playwright/test` and its matching Chromium. An accessibility scanner still needs compatibility review and a locked development dependency. No dedicated scanner skill is assumed.
- Image generation, Visualize and Sites skills were reviewed for fit. Raster generation, chat mockups and publishing are outside this slice. Keep the proposed mark in reviewed vector form. No new plugin, product page or hosted preview is required.
