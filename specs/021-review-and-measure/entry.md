# Feature 021 local entry

Synthetic local development starts from integrated Pair 019–020 revision `358c2f0` after the PR #9 check run passed 24 of 24 jobs. The review API requires `OUTCOMES_ENABLED=true` with patient portal and clinic shift enabled. The browser bundle requires `VITE_OUTCOMES_ENABLED=1`.

The review projection withholds free text from public consumers. The reporting implementation uses completed, non-overlapping Cairo calendar months, with a minimum provisional cohort of five and suppression of small attendance cells. No external records are used. The feature flag withdraws the new interfaces. Keep committed cases and audit records for review.
