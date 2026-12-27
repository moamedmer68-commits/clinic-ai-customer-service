# Feature 001 entry record

**Status** · Awaiting the accountable assignments and sign-off required by T001.

The project owner approved the scope, specification, technical plan and tasks at
`a56a9c0` on 2026-12-27 and ratified the constitution as 0.2.0.
See the [owner's decision record](../../docs/master/OWNER_RATIFICATION_0.2.0.md).

| Area | Approved implementation basis |
| --- | --- |
| D01 | Two read-only private directory operations with synthetic data on disposable infrastructure. |
| D02 | A live named staff session, a reviewed one-to-one link and a live projected session with the same digest and linked user. Legacy global roles confer no workplace rights. See the [credential bridge](data-model.md#credential-bridge). |
| Permissions | Apply the [authorization matrix](../../docs/master/AUTHORIZATION_MATRIX.md). Self-discovery before selection is limited to the verified actor's active assignments. The roster requires explicit clinic and branch selection and live `roster.read` authority. |
| Continuations | Bind pages to the live permission revision and reauthorise before checking the continuation. See the [revision rules](data-model.md#revision-and-withdrawal) and [HTTP contract](contracts/workplaces.md). |
| Evidence | Commit minimal evidence before disclosure. Commit denials through a separate restricted path after releasing a failed transaction. Audit unavailability blocks private results. See the [evidence contract](contracts/workplaces.md#failures-and-evidence). |

| Required assignment | Confirmed owner |
| --- | --- |
| Independent reviewer | Pending |
| Synthetic withdrawal fixture owner | Pending |
| Rollback owner | Pending |

Record the confirmed assignments and dated sign-off here before marking T001 complete
and starting the build. T027 separately requires two independent bilingual clinic
representatives to complete the label review.
