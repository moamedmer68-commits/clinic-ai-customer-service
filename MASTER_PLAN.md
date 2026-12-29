# CareDesk · master development plan

**Proposed for approval · 26 December 2026**  
Repository `moamedmer68-commits/clinic-ai-customer-service` · local branch `main` · baseline `ff219d9` · Egypt first

## Recommendation

Keep the tested ideas in the current assistant and build the first marketplace release around a reliable appointment. A patient can browse without an account, select a real branch, service and time, sign in once, review the exact charge and receive a durable booking reference. A receptionist sees that visit on the correct agenda. A shared doctor cannot be booked twice. Every step must still work with the assistant disabled.

The current code has bilingual accounts, chat, explicit proposal handling, stored handoffs and a transactional SQL booking option. It lacks a safe boundary for independent practices. Start with one narrow proof of clinic access before moving any patient data. Keep the current application and approved documents intact during design. The implementation decision is pending.

|Owner question|Proposed answer|Review first|
|---|---|---|
|What can ship first?|A manual, bilingual marketplace and clinic shift, minimum governance and privacy controls, cash at clinic|[Pilot scope](docs/master/MVP_SCOPE.md)|
|How does it stay safe?|Server-derived scope, forced row policies, shared scheduling authority, atomic commands and no model write privileges|[Isolation](docs/master/MULTI_TENANCY.md) and [scheduling](docs/master/DATABASE_DESIGN.md)|
|What is the commitment?|55–88 person-weeks for the pilot including baseline. 89–153 through a first integration tranche. Estimates assume roughly four effective contributors.|[Delivery plan](docs/master/IMPLEMENTATION_ROADMAP.md)|
|What needs a decision?|Scope, identity and brand, retention and region, scheduling policy, responsible staff, AI approval, money and launch target|[Decisions D01–09](docs/master/RISK_REGISTER.md)|
|What was actually checked?|Source evidence, existing project records, document structure, references and cross-document consistency|[Validation record](docs/master/VALIDATION.md)|

## Programme sequence

```mermaid
flowchart LR
  Base[0 Baseline] --> Scope[1 Isolation] --> Auth[2 Identity]
  Base --> UI[3 Bilingual foundation]
  Auth --> Supply[4 Clinic approval]
  UI --> Supply
  Supply --> Find[5 Discovery]
  Supply --> Book[6 Scheduling]
  Find --> Patient[7 Patient experience]
  Book --> Patient
  Book --> Desk[8 Clinic shift]
  Patient --> Ready[14 Release gates]
  Desk --> Ready
  Ready --> Pilot[15 Controlled pilot]
  Pilot --> AI[9 Optional assistant]
  Pilot --> Queue[10 Queue and messages]
  Pilot --> Money[11 Billing]
  AI --> Admin[12 Expanded controls]
  Queue --> Admin
  Money --> Admin
  Admin --> More[13 Selected connectors]
  More --> Repeat[Repeat 14 and 15 for each extension]
```

The diagram shows release order. Contract and synthetic work can overlap where [phase dependencies](docs/master/IMPLEMENTATION_ROADMAP.md) allow. Controls needed to safely operate each feature ship with that feature. Platform approval and suspension, privacy intake, basic handoff, cash reconciliation and audit cannot wait for advanced dashboards. A deferral of AI activation needs a documented decision on applicable historical gates.

## Reading map and document ownership

### Evidence, requirements and decisions

- [REPOSITORY_AUDIT.md](docs/master/REPOSITORY_AUDIT.md)
- [GAP_ANALYSIS.md](docs/master/GAP_ANALYSIS.md)
- [PRODUCT_REQUIREMENTS.md](docs/master/PRODUCT_REQUIREMENTS.md)
- [MVP_SCOPE.md](docs/master/MVP_SCOPE.md)
- [REQUIREMENTS_TRACEABILITY.md](docs/master/REQUIREMENTS_TRACEABILITY.md)
- [RISK_REGISTER.md](docs/master/RISK_REGISTER.md)

### Architecture, authorisation and data

- [SYSTEM_ARCHITECTURE.md](docs/master/SYSTEM_ARCHITECTURE.md)
- [ARCHITECTURE_DECISIONS.md](docs/master/ARCHITECTURE_DECISIONS.md)
- [MULTI_TENANCY.md](docs/master/MULTI_TENANCY.md)
- [AUTHORIZATION_MATRIX.md](docs/master/AUTHORIZATION_MATRIX.md)
- [DATABASE_DESIGN.md](docs/master/DATABASE_DESIGN.md)
- [DATABASE_MIGRATION_PLAN.md](docs/master/DATABASE_MIGRATION_PLAN.md)
- [API_DESIGN.md](docs/master/API_DESIGN.md)

### Assisted reception

- [AI_ARCHITECTURE.md](docs/master/AI_ARCHITECTURE.md)
- [AI_EVALUATION_PLAN.md](docs/master/AI_EVALUATION_PLAN.md)

### Product design and interaction

- [UI_UX_AUDIT.md](docs/master/UI_UX_AUDIT.md)
- [UI_UX_MASTER_PLAN.md](docs/master/UI_UX_MASTER_PLAN.md)
- [DESIGN_SYSTEM.md](docs/master/DESIGN_SYSTEM.md)
- [COMPONENT_LIBRARY.md](docs/master/COMPONENT_LIBRARY.md)
- [SCREEN_INVENTORY.md](docs/master/SCREEN_INVENTORY.md)
- [USER_FLOWS.md](docs/master/USER_FLOWS.md)
- [WIREFRAME_SPECIFICATIONS.md](docs/master/WIREFRAME_SPECIFICATIONS.md)
- [LOCALIZATION_PLAN.md](docs/master/LOCALIZATION_PLAN.md)
- [ACCESSIBILITY_PLAN.md](docs/master/ACCESSIBILITY_PLAN.md)

### Feature investment and viability

- [FEATURE_PORTFOLIO.md](docs/master/FEATURE_PORTFOLIO.md)
- [BUSINESS_MODEL.md](docs/master/BUSINESS_MODEL.md)
- [COST_ESTIMATION.md](docs/master/COST_ESTIMATION.md)

### Delivery and release evidence

- [IMPLEMENTATION_ROADMAP.md](docs/master/IMPLEMENTATION_ROADMAP.md)
- [SECURITY_AND_PRIVACY.md](docs/master/SECURITY_AND_PRIVACY.md)
- [DEVOPS_PLAN.md](docs/master/DEVOPS_PLAN.md)
- [PERFORMANCE_PLAN.md](docs/master/PERFORMANCE_PLAN.md)
- [TESTING_STRATEGY.md](docs/master/TESTING_STRATEGY.md)
- [VALIDATION.md](docs/master/VALIDATION.md)

### Spec Kit · first milestone only

- [specs/001-isolate-clinic-access/spec.md](specs/001-isolate-clinic-access/spec.md)
- [specs/001-isolate-clinic-access/checklists/requirements.md](specs/001-isolate-clinic-access/checklists/requirements.md)
- [specs/001-isolate-clinic-access/plan.md](specs/001-isolate-clinic-access/plan.md)
- [specs/001-isolate-clinic-access/research.md](specs/001-isolate-clinic-access/research.md)
- [specs/001-isolate-clinic-access/data-model.md](specs/001-isolate-clinic-access/data-model.md)
- [specs/001-isolate-clinic-access/contracts/workplaces.md](specs/001-isolate-clinic-access/contracts/workplaces.md)
- [specs/001-isolate-clinic-access/quickstart.md](specs/001-isolate-clinic-access/quickstart.md)

## Agent handoff after approval

1. Recheck the revision, any applicable AGENTS.md, the [legacy roadmap](ROADMAP.md), [approved direction](docs/DEVELOPMENT_PLAN_2026-11-29.md), [open gaps](docs/GAPS.md), constitution and feature selection. Scope any change to one approved spec. Record later decisions without erasing old evidence.
2. Use the requirement map to select the bounded feature, the roadmap for its entry and exit conditions, the data dictionary for invariants, the API design for transport and the permission matrix for access. In case of drift, stop that feature and reconcile the contracts before writing code.
3. For 001 the installed Codex skill is `$speckit-tasks`. After explicit approval only, invoke it for `SPECIFY_FEATURE_DIRECTORY=specs/001-isolate-clinic-access` with `SPECIFY_FEATURE_NO_PERSIST=1` set in the setup process. No persistent feature pointer was written. The exact next Codex prompt is shown below. Use a new `$speckit-specify` and `$speckit-plan` cycle for each later approved capability.
4. Never infer deployment, migration, commit or implementation approval from a plan. Record evidence separately for synthetic tests, clinic sign-off, production controls and each enabled vendor. This revision stops after specification and design.

### Next Codex prompt after approval only

```text
$speckit-tasks Use only specs/001-isolate-clinic-access. Set SPECIFY_FEATURE_DIRECTORY=specs/001-isolate-clinic-access and SPECIFY_FEATURE_NO_PERSIST=1 for setup. Generate tasks for 001 only. Do not implement.
```
