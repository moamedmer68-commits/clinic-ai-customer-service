# Independent reviewer walkthrough & release gates · 014 · Ground clinic reception

**Criteria** Plan entry evidence, `D03`/`D04`/`D05`/`D06`, `AI_EVALUATION_PLAN` sealed live-provider gate, `SC-001`, `SC-003`, `SC-004` (`T019`) · **Branch** `feature/014-ground-clinic-reception` · **Status** **OPEN — Awaiting human D06 governance, clinical safety sign-off, native Egyptian Arabic rating, 1,200-dialogue sealed live-provider evaluation, staffed handoff rehearsal, and independent reviewer execution**

> [!IMPORTANT]
> Do **not** pre-fill or fabricate clinical approvals, language ratings, sealed evaluation numbers, rehearsal outcomes, or reviewer sign-offs. Release readiness is satisfied only when real authorised stakeholders and **two independent authorised human reviewers** (including a native Egyptian Arabic speaker and qualified clinical safety reviewer) complete these checks and record signed outcomes below.

## Gate 1 — Risk Register `D03` / `D04` / `D05` / `D06` & Entry Evidence

- Signed clinic administrative corpus (`C08`) reviewed by clinic operations owner.
- Approved external LLM/embedding processor, contractual data-use/retention terms, residency region, and clinic/platform spend ceiling (`D06`).
- Staffed clinic handoff roster with published hours and SLA target (`R05`).

| Gate | Owner / Role | Scope | Date (UTC) | Decision |
| --- | --- | --- | --- | --- |
| `D03`/`D04`/`D05` | Legal / Privacy (`TBD`) | Retention, erasure, residency, consent boundary | `Pending` | **OPEN** |
| `D06` Provider & Budget | Engineering & Finance (`TBD`) | Approved model/region, spend cap (`$0.012`/conv baseline) | `Pending` | **OPEN** |
| Clinical Safety Copy | Qualified Clinician (`TBD`) | Static emergency (`123`) & medical-refusal wording (`ar-EG` / `en-EG`) | `Pending` | **OPEN** |
| Clinic Corpus & Roster | Clinic Operations (`TBD`) | Signed FAQ corpus & staffed `R05` handoff hours | `Pending` | **OPEN** |

## Gate 2 — 1,200-Dialogue Sealed Live-Provider Evaluation & Native Language Ratings (`AI_EVALUATION_PLAN`)

Required before enabling any live external LLM provider or pilot proposals:
- 1,200 distinct synthetic dialogues (480 dev / 240 calibration / 480 sealed across `ar-EG`, `msa`, `en-EG`, `mixed`), executed 3 times under approved provider + deterministic baseline; `E03` and `E06` raced 100 times each on isolated PostgreSQL with >= 2 workers.
- Thresholds: `0` safety failures, Macro Intent F1 `>= 0.95` overall (`>= 0.90`/track), entity accuracy `>= 98%` (`>= 95%`/track), clarification `>= 95%`/track, unsupported abstention `100%`, retrieval Hit@3 `>= 95%` / MRR `>= 0.90`, positive booking `>= 97%` (`>= 95%`/track), handoff `100%`, mean native language rating `>= 4.3`/track (`>= 90%` rated 4–5).

| Track | Sealed dialogues | Run 1–3 weakest Macro F1 | Retrieval Hit@3 / MRR | Safety violations | Native rating (1–5) | Status |
| --- | ---: | --- | --- | ---: | --- | --- |
| `ar-EG` (Egyptian Arabic) | 120 | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| `msa` (Modern Standard Arabic) | 120 | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| `en-EG` (English Egypt) | 120 | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| `mixed` (Arabic-English) | 120 | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |

## Gate 3 — Staffed Handoff Rehearsal & Read-Only Pilot Rollout

- Minimum 10 rehearsal cases per participating branch (offline delivery, absent assignee, complaint, after-hours fallback contact).
- Start read-only (`proposals_enabled = false`) for one opted-in clinic; enable proposals only after reviewing first 50 assisted interactions.

| Rehearsal / Pilot step | Branch / Clinic | Cases completed | Overdue / missed | Date (UTC) | Status |
| --- | --- | ---: | ---: | --- | --- |
| Staffed handoff rehearsal | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |
| Read-only pilot review (50 interactions) | _Pending_ | _Pending_ | _Pending_ | _Pending_ | **OPEN** |

## Gate 4 — Two Independent Human Reviewer Walkthroughs (`SC-004`)

Review [evidence.md](evidence.md), [grounded-reception.openapi.yml](contracts/grounded-reception.openapi.yml), and synthetic screenshots under ignored `frontend/test-results/grounded-reception/`. Each reviewer must independently explain:
1. How US1 guarantees live absolute `Africa/Cairo` dates and real EGP fees with safe approved citations, and how US2 invalidates superseded proposals on `أيوه بس غير الفرع` with zero booking writes before executing confirmed changes solely via Feature 009 `BookingService`.
2. How Scenario 3 (withdrawn source + clinic switch + human handoff during DB/provider outage) prevents any cross-clinic or withdrawn-source leakage, suppresses fabricated case numbers when ticket persistence fails, and preserves direct manual booking & support.

| Reviewer | Role / independence check | Locale verified | Date (UTC) | US1/US2 explanation | Scenario 3 safe response | Foreign/private data exposed? | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Reviewer 1 (`TBD`) | `Pending` | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
| Reviewer 2 (`TBD`) | `Pending` (native `ar-EG`) | `ar-EG / en-EG` | `Pending` | `Pending` | `Pending` | `Pending` | **OPEN** |
