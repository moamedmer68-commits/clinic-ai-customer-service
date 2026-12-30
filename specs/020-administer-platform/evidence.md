# Feature 020 local evidence

The dedicated PostgreSQL 16 suite passed 4 checks for default-off routing, round-trip migration and RLS, immutable audit and guarded downgrade, independent suspension and rollback, and platform publication-stop precedence. It also verified that a clinic owner can select an approved theme and cannot submit arbitrary colors or bypass the publication stop.

The integration branch extends the PostgreSQL suite to verify that an audit export is session-bound, stops after reviewer role withdrawal, and can be consumed only once. Both focused Edge Playwright scenarios passed, covering the decision flow and controlled download. TypeScript and both Vite builds passed. The default-off build emitted zero platform admin assets. Remaining acceptance is listed in [review](review.md).
