# Phase 1 model · 017 · Extend local discovery

Use approved branch coordinates, active provider and disjoint branch/provider date ranges. End old terms before change. Display applicable dates in branch time. Never store individual policy numbers or infer enrolment. Hidden or withdrawn reviews cannot affect aggregates.

## Relevant records and relationships

The [dictionary](../../docs/master/DATABASE_DESIGN.md) governs types and relationships. These are dependencies and projections, not permission to create or read entire tables. Inherit UUID, creation time and mutable revision. T is tenant root, C requires clinic, B adds matching branch, I is personal, G restricted shared and X explicitly dual. Validate composite parent keys. A missing scope never permits a tenant read. The second code names the dictionary retention class.

| Record | Scope / retention | Fields and links | Keys | Rules and transitions |
| --- | --- | --- | --- | --- |
| `areas` · Dependent locality | G / M | `governorate_id → governorates`, `code text`, `name_ar text`, `name_en text`, `active boolean` | U(governorate,code), K(name_ar) | Enforce parent, retire by mapping replacement. |
| `branches` · Place, contact and clock | C / M | `area_id → areas`, `code text`, `name_ar text`, `name_en text`, `address jsonb`, `public_phone text`, `tz text`, `lat numeric(9,6)?`, `lon numeric(9,6)?`, `status text` | U(code), K(area,status) | Valid IANA zone, Egypt default Africa/Cairo, both coordinates in range or both absent. Close to new bookings before retirement. |
| `branch_insurance` · Accepted payer at location | B / M | `provider_id → insurance_providers`, `valid_from date`, `valid_until date?`, `terms text` | U(branch,provider,valid_from), X(branch,provider,date period) | Current acceptance only. No guarantee of individual coverage. End before change. |
| `insurance_providers` · Payer directory | G / M | `code text`, `name_ar text`, `name_en text`, `active boolean` | U(code) | Approved code and translations. Retire listing. |
| `reviews` · Verified patient feedback | B / B | `appointment_id → appointments`, `stars integer`, `body text`, `status text`, `published_at timestamptz?` | U(appointment), K(status,published_at) | Completed visit, verified beneficiary, 1–5 stars, moderated → published or hidden. Resolve doctor and patient through appointment. |

## Verification boundary

Deny location, revoke while loading, inspect synthetic telemetry for coordinates and compare keyboard list with map. Expire one agreement across two branches and withdraw the only eligible review. Verify the remaining filter choices. Keep fixtures synthetic. Apply approved retention and hold decisions to evidence and derivatives. No migration is authorised.
