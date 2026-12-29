# Interface contract · 017 · Extend local discovery

POST /directory/nearby accepts valid coordinates after permission and returns approved cards with distance. GET /directory/insurers and GET /directory/doctors accept network and area filters as applicable. GET /directory/doctors/{id}/reviews is a conditional 021 read. A failed provider preserves manual area and price filters.

## Transport and access

Families · CAT, REV. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| G02 Search `/search` G | CAT SCH REV query, governorate/area, availability, fee, insurance, gender, rating, sort and doctor rows | Select doctor → G05, filter, compare G06, map G04 | row shapes → broaden area → preserve query → refreshed count | Find. Changing relevance, price or earliest time keeps filters. Duplicate names have distinct branch and specialty. |
| G04 Nearby `/nearby` G | CAT location permission, list, map and matched pins | Select location → G07, enter area or return G02 | map placeholder → widen radius → manual location → matched list | Find. Refusing location keeps the list operational and selecting a pin focuses its row. |
| G05 Doctor `/doctors/:id` G | CAT SCH REV ME portrait, qualifications, verified status, branch, service, fee, times, reviews | Pick time → B01, favorite or open G07 | header shape → next date → refresh prices → selected offering | Detail. Changing branch resets duration, price and time. Guest favorite requests sign-in. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X15 Maps and nearby | 5 P2 | Reviewed coordinates and map vendor | Permission denial preserves area list, coordinates excluded from logs |
| X16 Insurance directory | 5 P2 | Approved branch payer periods | Show effective date and avoid coverage guarantees |
