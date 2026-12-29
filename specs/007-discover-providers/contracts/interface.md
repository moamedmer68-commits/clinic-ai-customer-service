# Interface contract · 007 · Discover verified providers

GET /directory/doctors and /directory/clinics accept q, specialty, governorate, area, gender, price bounds, sort, compare IDs and optional interval. Return public cards and next_cursor. GET /directory/doctors/{id} and /directory/clinics/{id} expose approved branch details only. GET B/slots supplies verified dates. Canonical public QR links contain no credential.

The optional `date` or half-open `date_from` and `date_until` interval is part of the live SCH integration. Fixture availability is development-only and keeps the public date control disabled. If a previously valid date query is opened when SCH is unavailable, return an explicit unavailable state and offer a deliberate directory-only search with the other criteria preserved. The [OpenAPI definition](provider-discovery.openapi.yml) fixes the default-off CAT transport, including offering IDs for comparison.

## Transport and access

Families · CAT, SCH. Use the [v1 catalogue](../../../docs/master/API_DESIGN.md) only for the slice above. Base `/api/v1`, C = `/clinics/{clinic_id}`, B = `C/branches/{branch_id}`. Public projections contain approved fields only. Require the [permission matrix](../../../docs/master/AUTHORIZATION_MATRIX.md) for each private operation. Derive actor and scope, verify audience, membership or ownership again at use, and audit sensitive decisions. No private caching.

For applicable operations use opaque scoped cursors, If-Match on mutable revisions and Idempotency-Key on business commands. Return 200 for reads and decisions, 201 for creation, 202 with status for deferred work and 204 for removal. Return error.code, safe localised message and request_id. Use 401 expired identity, 403 denied operation, indistinguishable 404 for missing or foreign records, 409 conflict, 410 expired proposal, 412 stale revision, 422 invalid input, 429 limited and 503 unavailable. Never substitute another clinic or report success on an uncertain write.

## Interaction and acceptance

| Screen and role | Information | Action | Loading → empty → error → success | Responsive acceptance |
| --- | --- | --- | --- | --- |
| G01 Home `/` G | CAT SCH specialty search, location, next available rows, trust links | Search → G02, browse G03 or sign in I01 | search shell → manual entry → retry catalog → suggestions | Find. Guest sees a working search without authentication or AI. |
| G02 Search `/search` G | CAT SCH REV query, governorate/area, availability, fee, insurance, gender, rating, sort and doctor rows | Select doctor → G05, filter, compare G06, map G04 | row shapes → broaden area → preserve query → refreshed count | Find. Changing relevance, price or earliest time keeps filters. Duplicate names have distinct branch and specialty. |
| G03 Directory `/specialties` G | CAT alphabetic specialties, area facets, clinic list | Choose specialty → G02, clinic G07 | group shell → clear area → retry → filtered matches | Find. Alias lookup reaches same specialty ID in both scripts. |
| G05 Doctor `/doctors/:id` G | CAT SCH REV ME portrait, qualifications, verified status, branch, service, fee, times, reviews | Pick time → B01, favorite or open G07 | header shape → next date → refresh prices → selected offering | Detail. Changing branch resets duration, price and time. Guest favorite requests sign-in. |
| G06 Compare `/compare` G | CAT SCH REV chosen doctors, fee, travel area, earliest time, count | Choose → G05, remove or add via G02 | columns → browse → omit unavailable entry with notice → comparison | Work. Two to three choices align on service and currency or disclose mismatch. |
| G07 Clinic `/clinics/:id` G | CAT SCH branches, address, hours, policies, approved contacts and roster | Select branch → G05, directions or P09 | branch shell → no published roster → manual refresh → branch detail | Detail. Only approved branch contacts appear. Shared QR links open public records only. |

Apply the [responsive profiles](../../../docs/master/SCREEN_INVENTORY.md), [design system](../../../docs/master/DESIGN_SYSTEM.md) and [accessibility review](../../../docs/master/ACCESSIBILITY_PLAN.md). Test RTL and LTR, keyboard return, screen reader feedback and narrow layouts. Shared screens show the full destination. Hide features beyond the approved slice.

The interaction table gives shared screen context. In 007, G05 ends at the selected public branch and service; the booking, favorites and reviews actions are outside this slice. G02 omits maps, insurers and verified ratings. G07 shows approved details and the public print link. Suspended or unavailable destinations show a return to search and omit booking actions and private information.

## Separately gated portfolio checks

| Capability | Priority and phase | Prerequisite | Acceptance |
| --- | --- | --- | --- |
| X24 Clinic QR codes | 5 P1 | Stable public URL and print preview | Scan opens correct approved page with no private token |
| X25 Custom clinic pages | 5 P1 | Public slug and approved facts | Suspension hides calls to action immediately |
