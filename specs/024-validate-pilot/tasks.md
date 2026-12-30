# Tasks · 024 Validate a controlled pilot

- [x] Add strict synthetic pilot scorecard evaluator and CLI (`deployment/pilot_scorecard.py`) enforcing independent 7-day / 50-confirmation gates, distinct conversion/lost-slot denominators, small-group suppression (< 5), per-language >= 90% unaided checks, `1 -> 3 -> 10` cohort caps, and fail-closed `owner_signoff = "OPEN"`.
- [x] Add controlled pilot runbook (`deployment/runbooks/pilot.md`) covering entry prerequisites, daily reconciliation, and incident freeze/rollback.
- [x] Add PG16 cohort rehearsal tests (`tests/validate_pilot/`) exercising two branches + shared doctor, manual `ar-EG`/`en-EG` booking, clinic cash, offline-assistant support intake, cross-tenant isolation, and incident freeze preserving existing visits.
- [ ] Collect written legal, privacy, clinic, and owner sign-off (D01, D03, D04, D05, D07, D08, SC-003, native Egyptian Arabic review) before any live pilot wave.
