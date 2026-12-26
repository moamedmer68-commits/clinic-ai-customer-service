# Planning validation record · 26 December 2026

**Result** — ready for owner review of the [programme](../../MASTER_PLAN.md) and [first milestone](../../specs/001-isolate-clinic-access/plan.md). No application, migration, deployment or release acceptance is implied.

## Workflow evidence

- Matched local origin and reviewed `main` at `ff219d9`, 164 tracked files. No applicable AGENTS.md found in project or parent directories. Some historical pytest scratch directories denied enumeration. They are outside the planned document paths. No use of runtime records or personal credentials. No remote HEAD comparison.
- `specify version --json` reported CLI 1.5.1. The [local configuration](../../.specify/init-options.json) selects Python, Codex skills and sequential directories. The installed names are `$speckit-specify` and `$speckit-plan`. Slash text is not a shell command. No feature folder existed initially. [Constitution](../../.specify/memory/constitution.md) contains template placeholders, so the first plan records proposed pre- and post-design checks and leaves ratification open.
- Applied the installed specification workflow. Ran `.venv/Scripts/python.exe .specify/scripts/python/resolve_template.py spec-template --json` and used the resolved template for [001](../../specs/001-isolate-clinic-access/spec.md). The [requirements checklist](../../specs/001-isolate-clinic-access/checklists/requirements.md) covers requirements quality only.
- Ran `.venv/Scripts/python.exe .specify/scripts/python/setup_plan.py --json` at repository root. Used temporary `SPECIFY_FEATURE_DIRECTORY=specs/001-isolate-clinic-access`, `SPECIFY_FEATURE=main` and `SPECIFY_FEATURE_NO_PERSIST=1` so only Markdown planning files were added. No permanent feature pointer, configuration or branch change. The returned spec, plan and directory target 001. The [master plan](../../MASTER_PLAN.md) gives the next prompt including selection.
- Ran `.venv/Scripts/python.exe .specify/scripts/python/check_prerequisites.py --require-spec --json`. It resolved 001 and listed research, data model, contracts and quickstart. No extensions.yml hooks were registered at checks. No task generation or implementation workflow ran.

## Static coverage checks

|Check|Result and interpretation|
|---|---|
|Document structure|41 Markdown files including this record. Central index links each companion. Local destinations checked on disk, 25 distinct external references opened through web research. External links and historical archive tokens may change.|
|Historical evidence|43 classified audit entries. All 25 previous docs named in audit, all original gap IDs accounted for. [Conflicts and replacement gates](GAP_ANALYSIS.md) preserve automatic signup, legacy account rights and bounded confirmations.|
|Requirements|27 IDs match trace rows and map to phases 0–15. 16 phase exit checks. 33 feature investment rows cover optional and additional features. Future spec names are proposals only.|
|API and screens|77 unique screen IDs and routes, each with four ordered states, a flow reference and a recognised family. All 18 API families used. 14 priority wireframes. Later optional controls stay hidden until corresponding gates.|
|Storage and contracts|72 entity names equal ERD nodes. 190 labelled references matched dictionary FKs including inherited clinic and branch context. API backing names match the dictionary except the explicit external telemetry projection. No DDL generated.|
|Testability|25 programme scenarios and 18 AI cases, separate 1,200-dialogue design. Thresholds are targets. No measurements asserted.|
|Diagrams and prose|13 Mermaid blocks, balanced fences, consistent Markdown table columns and no unresolved feature template markers. Diagrams have not been visually rendered.|
|Change scope|No tracked differences staged or unstaged. Existing untracked tooling preserved. New deliverables are Markdown only.|

## Design consistency review

1. Every private access path has a server-side actor and scope. Shared doctor scheduling, public directory, self service and platform support are explicit exceptions to single-clinic reads with restricted projections. Authorisation and SQL isolation still require independent runtime proof.
2. Availability, versions, frozen pricing, hold expiry, booking status and idempotency agree across data, API, assistant and screens. Lost responses require lookup. No assistant or provider callback independently grants a booking. Same-branch pilot moves only. No automatic reverse cutover after new writes.
3. Minimum approvals, support, audit, receipt and continuity controls precede the pilot. Feature phases 9–13 expand them. The pilot sequence requires phases 14 and 15 ahead of those expansions. Later activations repeat these gates. Privacy, retention, payments and transfers need professional review.
4. Review reconciled dashboard notification read status, masked device labels, clinic policy versions, expiring usage overrides, ticket replies, audit exports, alert acknowledgement, admin revocation and optional maps and family timing against the interface and data model.
5. [Open decisions](RISK_REGISTER.md) remain on scope, reviewers, clinical facility evidence, data region, retention, vendors, booking policy, cost, staffing, constitution and operations. Estimates exclude unforeseen approvals and data repair. No absolute production-readiness claim.

**Limitations.** Static source and document review only. No browser walkthrough, application tests, live AI requests, SQL test, load benchmark, production data verification or legal opinion. Future agents must collect real implementation evidence under the [test plan](TESTING_STRATEGY.md).
