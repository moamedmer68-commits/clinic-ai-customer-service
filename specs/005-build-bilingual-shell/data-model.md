# Phase 1 model · 005 · Build the bilingual shell

Transient state key = audience, scope revision, route, locale and selected opaque ID. Discard private state on logout, role loss or clinic change. Keep only non-sensitive preferences locally. No domain schema or write authority.

## View transitions

Idle → loading → ready, empty or error. A retry starts a fresh scoped request. Expiry discards unsafe fields and returns to sign-in. A direction change preserves logical order and emits no command. The [component library](../../docs/master/COMPONENT_LIBRARY.md) owns per-control inputs and events.

## Verification boundary

Exercise forms, dialogs, calendar/list, notices and tables at 200% zoom and 50% copy expansion. Run keyboard, forced colours, NVDA, VoiceOver and TalkBack. Test mixed names and digits, stale requests and an interrupted Arabic review with no replay. Keep fixtures synthetic. Apply approved retention and hold decisions to evidence and derivatives. No migration is authorised.
