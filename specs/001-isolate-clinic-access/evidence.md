# Feature 001 local verification

**2026-12-27** · Implementation revision `450a225` · Synthetic data on PostgreSQL 16
in an internal Docker Desktop network.
The application ran through its normal FastAPI factory with the graph unavailable.
The isolated migration user owned the schema. The runtime user had no ownership,
role membership, schema creation or bypass privileges.

| Scope | Passed | Failed | Skipped | Notes |
| --- | ---: | ---: | ---: | --- |
| Feature 001 suite | 38 | 0 | 0 | 72.25 s. Covers the restricted role, pool reuse, HTTP contract, live authorisation, cursor changes, evidence, compatibility and migration recovery. |
| Existing application regression suite | 202 | 0 | 0 | 34.36 s. Feature tenancy was run separately. Existing PostgreSQL variants were collected separately with their dedicated database. |
| Existing shared-store PostgreSQL variants | 4 | 0 | 0 | 1.11 s. Four SQLite variants were deselected because the existing regression suite already exercised them. |

| Criterion | Status | Observed evidence |
| --- | --- | --- |
| SC-001 | Passed | 100 requests across overlapping sessions, a one-connection pool, assigned, sibling and mismatched branches. Zero unauthorised rows or revealing counts. |
| SC-002 | Passed | Twenty independent membership withdrawals. All 40 first subsequent requests returned the missing-resource response. Unrelated assignments remained usable. In-flight withdrawals were exercised both after buffering a page and at the audit insert. |
| SC-003 | Passed | A separate 100 authorised reads, all within 300 ms, with p95 of 189.8 ms. Reconciled 100 allow and three deny records by request ID. Audit outage returned 503 with no private response. |
| SC-004 | Pending | Automated duplicate-label and stable-reference checks passed. Independent recognition by two bilingual clinic representatives is pending. |

The migration tests verify empty upgrade, forced row policies, seeded downgrade and
re-upgrade, and preservation of legacy staff tables. Rolling back the application
flag removes both routes. Revoking schema usage from the runtime role fails closed
with 503. The automatically generated OpenAPI additions contain the two GET operations,
and the baseline operations compared equal with the flag off and on.

During development the Windows-host connection to the internal Docker network timed
out. The tests passed once the runner joined that network. A startup experiment with
empty libpq overrides caused HTTP fixture setup errors and was removed before the
final successful run. The suites reported dependency deprecation warnings from
Starlette/AnyIO and the existing LangGraph agent tests.

Run the [quickstart](quickstart.md) to reproduce the automated checks. T035 remains
open until T027 supplies the independent human evidence. This record covers local
verification only. See [the entry record](entry.md) for the outstanding reviewer
assignment and [the label review](label-review.md) for the acceptance exercise.
