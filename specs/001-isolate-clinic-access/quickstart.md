# Validation guide

Use the [disposable PostgreSQL 16 test runner](../../tests/tenancy/README.md) to exercise
the [HTTP contract](contracts/workplaces.md). The fixture applies the additive revision
using a migration role, then drives the two reads as a restricted runtime role with
synthetic legacy sessions. Use the internal test network for all rehearsals.
Results are recorded in [evidence.md](evidence.md).

1. Seed ten clinics with East and West. Assign a receptionist to A-East, a manager to A who is also a doctor in B, and a suspended subject. Verify the self list in both languages. Have two reviewers resolve matching names from labels and stable references.
2. Alternate 100 roster reads through two sessions and a pool of one, including wrong branch, foreign IDs and missing entries. Compare error status, shape and counts. Require zero leaks. Record a separate 100 authorised reads and check p95 ≤300 ms.
3. Withdraw membership while signed in, repeat 20 times with independent grants. Both sessions must fail on the first subsequent read. Test expired identity, disabled clinic, cursor reuse and rollback after failed access.
4. Interrupt audit recording. Expect 503 and no roster. Restore and reconcile correlation IDs against allowed and denied reads. Repeat without graph credentials.
5. Archive sanitised test counts, p95, policy matrix and reviewer evidence. Tear down only the disposable fixture. Any failed control blocks expansion.

Before the first read, reject duplicate mappings in both directions, stale authority versions, shared keys, mismatched session digests and link withdrawal. Verify no implicit legacy grants. Compare old and new routes with the flag off and on. Verify both forced policy directions and composite parent failures under the restricted role.

Use a separate writer connection for the withdrawal barrier. Commit withdrawal before the final decision and require the same 404 as absence, even with a prior cursor. Restore a suspended membership and require 409 on its earlier continuation, then a fresh authorised page. Repeat with role changes and timed expiry. Verify unrelated clinics still work. Fail grant audit and prove rollback. Confirm no raw target in validation logs. Rehearse migration recovery, router disablement and runtime privilege withdrawal. Record failures and skips separately.
