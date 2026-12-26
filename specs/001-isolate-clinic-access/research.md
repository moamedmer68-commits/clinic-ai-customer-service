# Phase 0 research · boundaries of trust

[Scope](spec.md) · [Programme decisions](../../docs/master/ARCHITECTURE_DECISIONS.md). Findings at ff219d9, 26 December 2026. These decisions resolve design questions for a synthetic slice only.

|Question|Decision|Rationale and evidence|Alternatives considered|
|---|---|---|---|
|Which identity?|Map a provisioned named staff principal to exactly one stable user via a reviewed link. Require live membership on every read.|`support/staff_auth.py` identify resolves revocable sessions but ROLES is global. Matching email is unsafe across practices.|Shared token has no individual accountability. Full sign-in replacement belongs to feature 002.|
|What data boundary?|One PostgreSQL 16 database, composite tenant keys and forced row security plus application policy.|Existing CI already exercises PostgreSQL. [Row security](https://www.postgresql.org/docs/16/ddl-rowsecurity.html) requires special care for owner bypass and separate write checks. A common doctor identity will need global collision checks.|Database per clinic complicates cross-clinic constraints. Filter-only repositories can miss joins.|
|How to discover assignments?|Restricted self-only assignment projection derives subject from the verified credential. Then scope one read transaction to one clinic and branch.|Avoid needing a user-provided tenant to discover permitted tenants. Never expose a global clinic directory through this path.|Trusting a tenant header or cached role fails the withdrawal test.|
|How to stage change?|Additive SQLAlchemy models with reviewed Alembic revisions in an isolated schema first, dedicated runtime and migration roles.|Current `main.create_app` initialises tables at startup. Reviewed deltas make grants and policy tests repeatable. Check [Alembic limitations](https://alembic.sqlalchemy.org/en/latest/autogenerate.html).|Startup creation lacks an upgrade history. No live dual writes for this slice.|
|What if checks fail?|Deny on uncertainty, append a minimal decision before sending private data, write denials through a separate constrained path.|The [OWASP authorisation guide](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html) informs the request checks. A rolled-back lookup must leave no private result.|Logging after response risks untraceable disclosure.|
|Can UI or AI unblock this?|Neither is a dependency. Contract fixtures and bilingual labels suffice.|The graph-dependent readiness in `main.py` would obscure policy tests. Test with no AI credentials.|A full dashboard would delay the first proof.|

Research inputs include parallel reviews of store boundaries, current authentication and UI context. No assumption of an approved constitution, production host, provider agreement or real clinic data.
