# Feature 005 entry record

**2026-12-28** · Local development requested. T001 awaits the remaining entry decisions and an assigned Arabic reviewer.

The session request authorizes Feature 005 development in the bounded synthetic gallery and asks to evaluate CareDesk as the provisional identity with the palette from the [design system](../../docs/master/DESIGN_SYSTEM.md). The [constitution ratification](../../docs/master/OWNER_RATIFICATION_0.2.0.md) carries the approved principles and records distinct, limited D01/D02 decisions for Feature 001.

## Proposed freeze for owner confirmation

| Area | Proposed entry baseline |
| --- | --- |
| D01 scope and identity | A local, opt-in fixture gallery for W01–W14 and 77 future route consumers. Keep the provisional CareDesk name, doorway and appointment-tick direction, and proposed palette. Preserve the existing entry point. The samples use synthetic data and run offline. |
| D02 audience and purpose | Public specialty search. Patient self-review. Staff branch roster with an explicit active clinic/branch pair. Separate read-only oversight sample with an explicit platform purpose. A display capability derives from the current synthetic fixture. Missing, foreign, expired or revoked authority withholds private results. |
| Bilingual errors | Freeze [interaction v1](contracts/interface.md), including “غير متاح” / “Unavailable”, “انتهت الجلسة” / “Session expired” and “تحقّق من الحالة” / “Check status”. Keep 403 and 404 indistinguishable. When required evidence is unavailable, use the localized 503 state. |
| Safe review and events | Freeze [model v1](data-model.md). Use an offset-bearing instant, Africa/Cairo, nullable EGP minor-unit fee, expiry and opaque choice, reference and revision. Confirm requires explicit activation. A timed-out confirmation allows only a scoped status check. Keep only synthetic decision code and opaque correlation in memory. |
| SC-004 | Run Playwright's Pixel 5 emulation in lockfile Chromium on pinned Linux. Fix 4× CPU slowdown, 1.6 Mbit/s down, 0.75 Mbit/s up and 150 ms latency. Use 20 cold contexts per locale, identical interactions and nearest-rank p75 for each metric. Apply the existing LCP, INP, CLS and compressed bundle targets in the [validation guide](quickstart.md). |
| Arabic reviewer | Assignment pending. The independent Arabic review and the two human validation results in T042/T043 are recorded separately once performed. |

The [design preflight](design-review.md) prepares T046. T001 requires owner agreement and the reviewer assignment before the gallery build starts.
