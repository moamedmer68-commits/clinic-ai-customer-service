# Experience strategy · UX-01

**Decision.** Keep the bilingual TypeScript client and replace the login-first composition in stages. Make a real visit the central object across search, selection, review, receipt and the clinic shift. The [audit](UI_UX_AUDIT.md) separates code evidence from usability hypotheses. The product patterns below are original proposals. Use marketplace discovery, provider comparison and schedule self-service as functional references without recreating another platform’s identity or layouts.

## Navigation by task

| Audience | Primary navigation | Preserve across navigation | Never carry across a boundary |
|---|---|---|---|
| Guest and patient | Find, Visits, Help, Me. Desktop adds explicit locale and notifications. Assistant accessible through Help or a clinic profile when enabled. | Safe query filters, selected offering, scroll position and review summary in memory through sign-in | Another subject’s drafts, expired holds, chat content or previous account details |
| Doctor | Today, Calendar, Patients, Profile. Performance and Reviews under More. | Date, authorized branch, current row | Other clinics’ patient identity or booking details. Indicate unavailable time only. |
| Receptionist | Today, Book, Waiting room, Handoffs. Receipts if granted. | Selected visit, source and focus after update | Previous branch search, phone contacts on lock, private conversation text |
| Owner and manager | Operations, Clinic, Team, Services, Reports. Billing limited to owners. | Active clinic, clearly labeled effective role and branch | Grants from a second role outside its scope. Prevent self-approval. |
| Accountant | Collection, Receipts, Close, Reports | Date and drawer, reference for pending operation | Clinical notes, medical history, chat and unrelated identifiers |
| Platform support | Assigned cases, scoped reviews and permitted service indicators | Case ID, expiry and reason for access | Unassigned cases and patient-level data from previous grants |
| Platform admin | Overview, Approvals, Accounts, Plans, Directory, Reliability, Audit | Redacted filters, operating environment and review queue | Raw prompts or credential files outside authorized review |

Render only granted modules and enabled features. Do not leave disabled “coming soon” destinations. Place Help, locale, account security and sign out consistently. Before switching workspace, warn about pending work, cancel stale fetches, clear private state and load fresh grants. Unsaved billing or booking operations must be reconciled in their originating context. Maintain a visible clinic, branch and subject banner on every sensitive action.

## Sequence and scope

[Screen contracts](SCREEN_INVENTORY.md) describe the target. The [MVP cut](MVP_SCOPE.md) controls initial delivery. Screen IDs are stable even if later implementations combine routes.

| Phase | UX deliverables and screens | Review evidence |
|---|---|---|
| 0–2 | Baseline journeys, protected account and invitation prototypes I01–I06. Identify negative role states and recovery paths. | Synthetic flow walkthrough with bilingual copy and denied access cases. |
| 3 | Route shells, accessible forms and lists, tokens and typed errors. Plan loading, offline, permission and status patterns before data connection. | Component states at 320px and wide desktop with RTL, keyboard and zoom. |
| 4 | C01–C06, D02, A02–A03. Restrict founder and invitee to application tasks. Preview basic public link first, release QR in phase 5 and branding in phase 12. | Clinic and doctor approval independent. Invalid evidence never publishes. |
| 5–6 | G01–G03, G05–G07 and D03–D05. Signed search fixtures replaced by actual availability before launch. | Branch changes invalidate prior terms. Duplicate names, closures and conflicts use safe explanations. |
| 7 | B01–B06, P01–P03, P12 and P13. Account receipt works without external delivery. | Both languages complete direct booking with AI disabled and recover from lost slot. |
| 8 | D01, D06, R01–R07 and F01–F03 in limited shift mode. Bring forward A01–A04, A10–A13 and S01 controls needed for safe pilot. | Staff run one shift with local registration, check-in, manual queue, case, cash receipt, total and audited correction. |
| 9 | C07–C08, P09–P10 and assistant handoffs. | Clinic switch, timeout, rejected knowledge and expired proposals never commit. |
| 10 | P07–P08, P11 and live R04/R07 enhancements. | Stale feed warning, manual refresh and delivery failure recover without duplicate state changes. |
| 11 | P14–P15, C09 and full finance workflows. | Distinguish paid, disputed, pending and reversed amounts after retry. |
| 12 | Full A01–A14 and S01, D07–D08 and governed public reviews P06. | Masked aggregates, moderation decisions and time-bound access have audit trails. |
| Post-pilot extensions | G04 and insurance filters extend phase 5. P04–P05 extend phase 7. C10, external integrations and mobile adaptation require phase 13 approval. | Declined permission, unavailable vendor and family revocation each leave a safe manual path. |
| 14–15 | Repeat quality gates and controlled observation for every cohort. | Signed acceptance evidence, rollback rehearsal, supported operations and results by locale. |

## Interaction decisions

- **Fewer steps.** Guest sees real fees and openings. A returning patient with a preselected service can select one slot, review and explicitly confirm. Prefill verified profile data. Collect only unresolved details. Avoid a second summary after a review unless terms changed. Compare two or three doctors on matching service and area.
- **Confident commitments.** A selected time is provisional. A hold has its own expiry. Only a server receipt establishes success. Keep prior booking visible during move. Disable retries while resolving an unknown result. Show support reference on persistent failure. Offline browsing never suggests stale availability is bookable.
- **Fast desk.** Focus search on explicit shortcut or button. Offer remappable modifier shortcuts, initially Alt+Shift+F for Find and Alt+Shift+N for New, only after testing browser, AT and language-layout conflicts. Disable them in text editing and expose a shortcut toggle. Arrow navigation applies inside a focused composite only. Enter opens detail, Tab reaches the first permitted action and Escape closes. No shortcut commits a payment or cancellation. Keep the selected row stationary while live updates arrive.
- **Shared devices.** Provide visible Lock and switch account actions. Mask contact, limit visible rows, clear all private views at timeout and restore a generic sign-in surface. No offline cache of records, background booking replay or private data in location history.
- **Loading.** Separate public, patient, desk and platform bundles. Defer chat, maps, charts, payment SDKs and evidence previews until needed. Size portrait thumbnails and reserve stable row space. Keep direct booking free of model dependencies. Cancel obsolete typeahead requests, paginate long lists and retain an accessible list without virtualization.

## Validation and product decisions

Measure the [pilot funnel](MVP_SCOPE.md) with coarse device, locale, step and outcome only. Do not send search text, patient IDs, specialty, location, free text or session replay to marketing analytics. Aggregate above approved thresholds. Report lost slots, abandonments, expired confirmations and return-to-edit independently. Compare against the first measured baseline before promising an uplift.

Proposed usability study after formative review uses at least ten participants per language with mixed device familiarity and five staff operators on synthetic data. Require ≥90% unassisted completion per language for direct book, change and cancel. Target median returning patient time ≤90 seconds from profile to receipt, selected-visit check-in within two intentional actions after identity verification, and median returning caller entry ≤60 seconds. Require zero wrong-clinic, wrong-person or false-success outcomes. Record assistance, error recovery and time to resume after interruption. Treat these as release targets, not measured results. Validate assumptions about chosen fonts, preferred time format, public review policy, identifiers for check-in and assistant visibility with native speakers and clinic leads.

## Design handoff

A screen is ready when [journey](USER_FLOWS.md), [wireframe](WIREFRAME_SPECIFICATIONS.md), API samples, data permissions, all states, focus order and bilingual text agree. Design signs visual and motion states in [design system](DESIGN_SYSTEM.md) and [component library](COMPONENT_LIBRARY.md). Engineering verifies server errors, deep links and stale responses. QA signs [localization](LOCALIZATION_PLAN.md) and [accessibility](ACCESSIBILITY_PLAN.md) with screenshots, keyboard and assistive technology evidence. Product approves measured conversion and staff safety before rollout.
