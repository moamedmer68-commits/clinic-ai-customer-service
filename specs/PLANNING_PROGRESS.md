# Planning checkpoints · 2026-12-26

Branch `planning/complete-feature-specifications` · baseline `dcef8de`.
Scope ends at design. Keep 001 byte-identical. Never run task generation, implementation,
migration, push or merge during this review.

| Checkpoint | Evidence |
| --- | --- |
| Constitution | Draft 0.1.0 reviewed against the scaffold. Ratification pending. |
| 001 | Seven original artifacts preserved. See baseline revision. |
| 002–005 | Design and static checks complete · define migration, account security and bilingual foundations |
| 006–009 | Design and static checks complete · specify clinic publication, discovery and booking authority |
| 010–013 | Design and static checks complete · plan patient rights, clinic shifts and support |
| 014–016 | Design and static checks complete · specify grounded reception, queue delivery and payment reconciliation |
| 017–019 | Design and static checks complete · plan local discovery, delegation and subscriptions |
| 020–022 | Design and static checks complete · define platform oversight, reporting and connector gates |
| 023–024 | Design and static checks complete · document recovery rehearsal and controlled pilot gates |
| Portfolio | [Index](../FEATURE_INDEX.md) and [validation report](PLANNING_VALIDATION.md) complete. Await approval. |

To audit or resume, verify branch, status and the latest checkpoint commit with
`git log --oneline -- specs/PLANNING_PROGRESS.md`. Compare each directory with the
[feature map](../docs/master/REQUIREMENTS_TRACEABILITY.md). Inspect any partial files
before resuming at the first incomplete group. Use one explicit directory per Spec Kit
cycle and disable persistent selection. Check artifact completeness, acceptance,
dependencies, scoped contracts and exclusions before each focused commit.
The marks above concern documentation only. Runtime validation and approvals are separate.
