# Shell view model · v1

[Interaction rules](contracts/interface.md) and [component library](../../docs/master/COMPONENT_LIBRARY.md) govern this in-memory projection. No migration, HTTP, analytics or domain writes. Values are required unless explicitly optional or inapplicable.

|Type|Canonical fields|Rules|
|---|---|---|
|Route|`Route.audience`, `Route.title`, `Route.returnPoint`, `Route.id`|Public, patient, staff or admin. Nonempty translated title, stable route key and logical return anchor within that audience.|
|Scope|`Scope.subject`, `Scope.purpose`, `Scope.clinic`, `Scope.branch`, `Scope.revision`, `Scope.capabilities`|Private samples require an opaque subject, allowed purpose, opaque authority revision and an explicit list of display capabilities. Staff require a matching clinic and branch pair. Both are absent for public, personal and platform samples. Public has no subject or private revision. No wildcard from missing values.|
|View|`View.locale`, `View.direction`, `View.generation`, `View.selection`, `View.focus`, `View.feedback`, `View.phase`, `View.outcome`|ar-EG/rtl or en-EG/ltr. Monotonic integer generation starting at zero. Optional opaque selection and logical focus anchor. Optional localised feedback key. Phase is idle, loading, ready, empty, error, offline, stale, denied or expired. Outcome is none, pending, unknown or success.|
|Review|`Review.instant`, `Review.zone`, `Review.amountMinor`, `Review.currency`, `Review.termsRevision`, `Review.expiresAt`, `Review.reference`|Offset-bearing instant, Africa/Cairo zone, optional nonnegative integer fee in EGP minor units, currency EGP, opaque terms revision and absolute expiry. Require an opaque synthetic reference unique to the review attempt. Missing fee means unavailable.|
|Intent|`Intent.kind`, `Intent.selection`, `Intent.generation`, `Intent.termsRevision`|select, cancel, confirm, retryRead or checkStatus. Current generation required. Opaque selection required on select and confirm. Current terms revision required on confirm. No other payload.|
|Decision|`Decision.code`, `Decision.requestId`|Synthetic allow or deny and opaque fixture correlation only. No actor, resource, private text or persistent history.|

## Transitions

Key each read by audience, subject, purpose, clinic, branch, authority revision, route, locale, selection and generation. Advance generation before changing context or starting a replacement read. Reject late success, error, status and focus callbacks unless the whole key still matches, including A → B → A. Abort obsolete work and clear private content synchronously on authority loss, expiry, logout or switch, including overlays, announcements, history payloads, decision samples and cached drafts. Keep only a non-sensitive locale preference locally. Back and restored pages must validate scope before display.

Idle → loading → ready, empty, error or offline. Stale blocks action pending a fresh authorised read. Denied and expired clear the view. A language change remaps only still-authorised safe state to the new key and preserves the original instant, expiry and pending intent guard. Never reissue an intent during remapping.

Selection begins with no outcome. Confirmation moves to pending once per current review. Bind status checks internally to the same review reference, subject, purpose, scope, authority revision and terms. Keep that binding across a locale-only change, discard it on authority loss and reject mismatched receipts. If language remapping invalidates an in-flight completion, mark the outcome unknown and allow a new status check under the current key. Only matching synthetic receipt evidence permits success in ready. Timeout moves to unknown and permits only a scoped status check. A definitive no-effect result returns to review for a new explicit decision. Changed terms invalidate the old review. No success follows a local click alone.
