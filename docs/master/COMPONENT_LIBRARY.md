# Shared component specifications

Plan for `frontend/src/ui` primitives, `patterns` for composed controls and feature-owned domain components. UI receives typed display data, current capabilities, loading/error status and event handlers. Network, authorization, time calculations and retry policy stay outside primitives. Use [tokens](DESIGN_SYSTEM.md). Native controls take precedence. Every component needs named examples in both directions, with long strings, focus, zoom, reduced motion, unavailable data and permission loss.

| Component | Contract and variants | Interaction and validation |
|---|---|---|
| Button / IconButton | Label, intent, pending text, disabled reason, pressed where applicable | One primary per decision. Enter/Space, duplicate guard, preserve width, accessible name for icon. |
| Field / Phone / Password | Persistent label, description, autocomplete, required, error id | Announce correction, allow paste, keep cursor through direction changes. Password reveal toggles with current state. |
| SearchBar / Autocomplete | Query, categories, stable IDs, aliases, pending, count | Debounce 250ms, cancel stale requests. Combobox arrows, Enter selects, Escape closes, exact text submission available. |
| Select / Menu | Selected id, options and groups or discrete actions | Native select for finite choices. Menu focus returns to trigger. Do not substitute command menus for form fields. |
| FilterSet / AppliedChip | Draft plus committed filters, per-filter count, Reset | Mobile sheet applies together. Remove one chip with named button. Sort independent of filters. Preserve scroll anchor on Back. |
| DoctorRow / ClinicRow | Portrait, verified scope, specialty, location, branch, price, next visit | Heading link plus separate slot and compare controls. Never nest buttons. One branch per quote, distinguish identical names. |
| Rating / Price | Mean, count, verification label, amount in minor units, currency, service, payable terms | Provide textual values. Empty rating reads “No verified reviews”. Unknown price blocks confirmation. Zero only when explicitly provided. |
| AppointmentCard / VisitSummary | Subject, date, status, doctor, branch, service, amount, allowed transitions | Receipt link for confirmed visit. Banner for changed details. Never infer success from local state. |
| Calendar / TimeSlots | Zoned days, disabled reasons, selected ID, duration and freshness | Date list alternative, radio group for slots. Preserve focus on refresh. Reset stale selection, announce alternatives. |
| TopBar / Sidebar / BottomNav | Landmark name, route set, active destination, scope | Current link uses aria-current. Drawer collapse restores focus. Mobile shows short labels and switches More destinations into one list. |
| Modal / Drawer | Label, description, initial focus, cancellability, return target | Modal blocks background interaction, Escape closes safely. Persistent detail pane is nonmodal. Warn before abandoning changed forms. |
| ConfirmAction | Versioned summary, risk, explicit verb, expiry, server result | Default to safe choice on destructive actions. Send once. Resolve timeout via current status before retry. |
| Table / Pagination | Named headers, sorting, cursor, selection id, row commands | Server pagination, announce count and sort. Narrow view uses labeled rows. Avoid losing selection on refresh. |
| Tabs | Labeled set and active panel | Arrow/Home/End navigation, manual activation for remote data. Use real links for separate routes. |
| Toast / Notice / NotificationInbox | Severity, short update, persistent destination, unread count | Polite result once. Persistent inline details for failures or decisions. Never rely on a transient toast as proof. Hide sensitive preview on lock. |
| Chart / Metric | Range, unit, sample, timestamp, data table | Match currency totals and textual trends. Include patterns and labels, keyboard detail. Suppress small cohorts under privacy policy. |
| ChatLog / MessageBubble | Sender, timestamp, direction, turn ID, cited evidence or typed outcome | Render plain text, announce only added messages, mark assistant identity, manual booking always available. |
| SuggestionChip / Handoff | Localized prompt or action, destination, status | Chips may begin a query. A mutation always needs explicit review. Show a case reference only on server acceptance. |
| Skeleton / Empty / Error / Offline | Section shape, state code, recovery verb, last update | Hide placeholders from AT and mark region busy. Separate no data, no match, no access and disconnected. Block writes offline. No background replay of bookings. |
| ScopePicker / ShiftBar | Authorized clinic and branch IDs, active clinician, effective date | Changing context invalidates scoped requests and drafts after warning. Reset dependent form values. Server rechecks access. |
| QueueLine / QueueNumber | Non-identifying token, status, last sync and range if available | Stale label and refresh on disconnect, announce meaningful changes without shifting focus. Never expose another patient's name publicly. |
| FilePicker / EvidencePreview | Allowed type/size, scan and review status, expiry | Show uploaded and approved as separate facts, retry failed transfer. Use protected preview for credentials. |
| MoneyEntry / Reconciliation | Currency, expected and actual minor amounts, discrepancy reason | Validate decimal precision, show before/after, block duplicate charge and separate posting from approval. |

**Promotion gate.** Design owns specs, engineering owns component semantics and QA owns snapshots. Add a new shared pattern only when a repeated need is identified or a safety-critical action needs a uniform contract. Document compatibility, deprecation window, consumers and migration example before removing variants. Test all keyboard sequences in [accessibility plan](ACCESSIBILITY_PLAN.md).
