# Feature 002 local entry record

The project owner and primary developer authorised local synthetic development and testing and approved the current [Feature 001 Workplace v1 contract](../001-isolate-clinic-access/contracts/workplaces.md) as the isolated rehearsal baseline. The owner assumed responsibility for local development decisions, synthetic test data, local rollback and recovery, Arabic feedback and prototype review. Feature 001 independent acceptance and Feature 002 independent acceptance remain open.

| Area | Local evidence |
| --- | --- |
| D02 | Use the approved 001 projection shape, named simulated actors, explicit clinic and branch, permission revisions and separately scoped import, result and audit roles. Workspace visibility conveys no authority over 002 or other clinics. |
| D04 | Use invented source rows only. Keep original rows and private keys in protected local staging. Apply a synthetic deletion and withdrawal journal in the restore scenario. No vendor or real patient source is part of the rehearsal. |
| D08 | The owner is accountable for disposable rollback and recovery. Use locked-down PostgreSQL 16 allocations and separately recorded restore evidence. Production operational targets and approval remain release matters. |
| Source baseline | The [source inventory](source-inventory.md) records two independently materialized read-only references, physical/database boundaries, source authority and the fenced test restore. A local rehearsal-key tag is required per authenticated runtime batch. |
| Test authority | Check denied or missing scope, cross-clinic branch claims, changed revision, withdrawn role, read-only source failure and audit outage. Retain minimal redacted evidence. Use Arabic and English reason labels in operator output. |
| Data and release | All fixtures are synthetic. Local entry authorises implementation and proof gathering. The two independent reviewer walkthroughs, production decisions and any live transfer remain separate gates. |

The target uses a separate dedicated Alembic history under `deployment/rehearsal/alembic/`. Its fixed database, marker, schema pattern and non-owner roles are verified at connection time. Composite scope references, tenant row policies, explicit global doctor interval constraints and immutable history apply within that disposable environment. The PostgreSQL source restore in the inventory is a baseline reference. Expanded target restore and safe history after handover require T039 results.
