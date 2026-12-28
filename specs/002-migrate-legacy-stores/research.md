# Phase 0 research · 002 · Reconcile legacy stores

[Scope](spec.md) · Repository design review at `dcef8de`. No live experiment.

## Decision and alternatives

**Decision** · Freeze the full shared-doctor group.

**Rationale** · Two apparently separate practices can occupy the same time.

**Alternative considered** · Independent clinic switches allow split ownership.

## Dependency and evidence review

Synthetic rehearsal only. A real transfer needs 006 mappings, 008–009 constraints, signed data authority and a separate cutover decision. Use the source-by-source [migration matrix](../../docs/master/DATABASE_MIGRATION_PLAN.md) and compare old and new writers.

| Programme evidence | Why it matters |
| --- | --- |
| TEN-02 | Two reconciliations agree, no unresolved occupied visit, restoration proven |

**Validation that could overturn the choice** · Restart after the slot stage with a changed row and a repeated name. Compare both fresh restores to the signed source ledger, confirm tombstones and require an empty delivery queue. Attempt a fenced legacy write and require refusal. Failure reopens the design question before implementation approval.

**Unresolved approvals** · D02, D04, D08 in the [risk register](../../docs/master/RISK_REGISTER.md). Use synthetic examples and keep the capability disabled outside review until the applicable decisions are recorded.
