# Relational design and booking invariants

Proposed logical model for the [master plan](../../MASTER_PLAN.md). Phases 1–2 introduce the isolation and identity subset, 4–8 add directory and reservations, 9–13 expand service features. Bring forward audit, privacy, handoff and financial controls before the first use of their data. Implement only the approved slice. [Legacy migration](DATABASE_MIGRATION_PLAN.md) covers coexistence.

## Reading the dictionary

Every relation has a server-assigned immutable `id uuid` primary key and `created_at timestamptz`. Mutable rows also have `updated_at timestamptz` and positive `version integer` incremented by compare-and-swap. Keys, time intervals and price snapshots referenced by historical facts cannot be edited. Never recycle identifiers. A question mark means nullable. An arrow is a UUID foreign key to the named table's id unless a composite constraint below strengthens it.

|Scope|Inherited columns and visibility|
|---|---|
|T|Tenant root. Own id serves as clinic key. Only approved listing fields may appear in public projections.|
|C|Clinic-owned. Required `clinic_id → clinics`.|
|B|Branch-owned. C plus required `branch_id → branches` under that clinic.|
|G|Shared dictionary or restricted platform operation. Access by explicit permission, expose only approved directory projections.|
|I|Private person or identity record. Access by self, verified authority or narrowly scoped service. A clinic receives a permitted projection via a relationship.|
|X|Explicitly dual scope. Inherit nullable `clinic_id → clinics`. Absent means a separate platform or private account operation. Require scope-specific actor and purpose. A missing context always denies tenant access.|

**Key notation.** U = unique, K = B-tree index, X in the keys column = exclusion constraint. Short keys such as doctor mean doctor_id. C and B keys start with clinic_id unless marked global. X scope keys list clinic explicitly if needed. Index all FK access paths including tenant prefixes. Add unique (clinic_id,id) and (clinic_id,branch_id,id) on scoped parents for matching FKs. Each optional branch must belong to the stated clinic. Where both sides can be platform-scoped, use separate validated platform and tenant references with mutually exclusive checks so a null never skips a required relationship. Use partial uniqueness for live rows, null-equal uniqueness where listed and a separate purge index on the relevant expiry column. Restrict parent deletion until dependent data has been processed.

All codes and state labels are constrained text. Use bounded, validated bilingual JSON objects with versioned schemas for labels and policy content. Numeric monetary values are integer minor units, currency is an uppercase ISO code, initially EGP. Never mix currencies in totals. Prices are nonnegative, charges and refunds positive. AI metering uses explicitly named millionths of a currency unit before invoice rounding. Periods are half-open, with finite start before end and optional unbounded upper only where marked. Store instants in UTC and the originating IANA zone for appointments. Record audit attribution on all sensitive writes, approvals, exports and reads.

## Retention key

These classes describe proposed disposition, subject to the [privacy plan](SECURITY_AND_PRIVACY.md), approved local retention schedules and documented legal holds. A code applies to every row below. Review legal periods for each purpose before production. Enforce the shortest authorized period on payloads separately from evidence.

|Code|End event and disposition|
|---|---|
|I|On unlink, closure or verified erasure remove contacts and credentials. Keep only pseudonymous keys needed by retained facts.|
|M|While configured or referenced. Retire old versions, then remove when historical dependencies end.|
|S|Invalidate at use, revoke or expiry. Scrub tokens and payloads when spent. Purge residual rows when replay checks end, retaining minimal audit evidence.|
|B|From visit, case or exception closure. Remove operational details when the approved service period ends. Unbooked past slots and ephemeral queue displays can expire earlier.|
|F|From period close or final settlement, whichever is later. Lock through approved accounting and dispute windows, then purge or irreversibly aggregate.|
|H|Close idle chats, then purge messages, summaries, checkpoints and retrieval traces within 30 days after close or earlier on authorized deletion.|
|A|Proposed 365-day evidence window from event or close, subject to purpose-specific approvals and longer required proof. Keep pseudonymous evidence only.|
|D|At withdrawal, replacement, access expiry or loss of purpose, revoke immediately and purge originals, derived data and copies under the approved schedule.|
|J|Purge successful work payloads after delivery and reconciliation. Keep deduplication receipts through the longest applicable retry, dispute and provider replay window. At least 24 hours for command idempotency.|
|R|Roll up after quota or accounting close. Strip request links, suppress small cohorts, then discard detailed rows under the metrics schedule.|

## Entity dictionary

### Identity, access and patient authority

|Relation and purpose|Scope / retention|Fields|Additional keys|Validation and lifecycle|
|---|---|---|---|---|
|`users` · Login principal|I / I|`display_name text`, `email text?`, `phone text?`, `password_hash text?`, `locale text`, `status text`, `auth_version integer`, `verified_at timestamptz?`|U(email) where set, K(phone), K(status)|Normalized unique email for email login. Validate E.164 phone but never assume exclusive family use. Automatic activation for new patients, preserved pending review for unresolved legacy cases. Active ↔ suspended → erased with credentials removed.|
|`roles` · Role dictionary|G / M|`code text`, `scope text`, `description text`, `enabled boolean`, `labels jsonb`|U(code)|Platform, clinic, patient scopes only. Retire after grants end.|
|`permissions` · Atomic capability|G / M|`code text`, `scope text`, `enabled boolean`|U(code)|Allowlisted operation plus resource scope. Retire closed.|
|`role_permissions` · Versioned grants|G / M|`role_id → roles`, `permission_id → permissions`, `valid_from timestamptz`, `valid_until timestamptz?`|U(role,permission,valid_from), X(role,permission,period)|Compatible scopes only. Close old grant before change.|
|`clinic_memberships` · Employment or owner link|C / I|`user_id → users`, `status text`, `joined_at timestamptz?`, `ended_at timestamptz?`, `auth_version integer`, `display_name text`, `public_staff_ref uuid`|U(user) while open, K(status), U(public_staff_ref)|Accepted invite or approved founder only. Invited → active ↔ suspended → revoked. Protect final active owner.|
|`user_roles` · Many roles per user|X / I|`user_id → users`, `role_id → roles`, `membership_id → clinic_memberships?`, `branch_id → branches?`, `granted_by → users`, `revoked_at timestamptz?`|U(user,role,clinic,branch) nulls equal while live, K(membership,revoked_at)|Clinic grant requires membership for same user. Null branch means all permitted branches there. Platform and patient grants require both scope keys absent. Revoke and bump version.|
|`invitations` · One-use staff join|C / S|`email_digest text`, `token_digest text?`, `role_id → roles`, `branch_id → branches?`, `invited_by → users`, `expires_at timestamptz`, `accepted_at timestamptz?`, `revoked_at timestamptz?`|global U(token_digest) when set, K(email_digest,expires_at)|Require verified recipient, current inviter authority and compatible grant. Atomically accept once or expire.|
|`sessions` · Revocable login|I / S|`user_id → users`, `token_digest text?`, `auth_version integer`, `device_label text?`, `mfa_at timestamptz?`, `last_seen_at timestamptz`, `expires_at timestamptz`, `revoked_at timestamptz?`|U(token_digest), K(user,expires_at)|Rotate on privilege change. Reject stale version, idle, expired or revoked.|
|`auth_challenges` · Reset, verify and step up|I / S|`user_id → users`, `kind text`, `digest text?`, `attempts integer`, `expires_at timestamptz`, `used_at timestamptz?`|U(digest), K(user,kind,expires_at)|Single purpose and use, bounded attempts. Revoke prior outstanding challenge on success.|
|`auth_factors` · Enrolled MFA devices|I / I|`user_id → users`, `kind text`, `credential_ref text`, `confirmed_at timestamptz?`, `revoked_at timestamptz?`|U(credential_ref), K(user,kind)|Opaque key vault reference or public credential identifier. Verify before activation. Destroy secret on removal.|
|`login_throttles` · Shared abuse windows|G / S|`bucket_digest text`, `window_start timestamptz`, `attempts integer`, `blocked_until timestamptz?`|U(bucket_digest,window_start), K(blocked_until)|Bounded buckets, attempts ≥ 0. Expire after window and lock end.|
|`patients` · Person receiving care|I / I|`user_id → users?`, `display_name text`, `birth_date date?`, `status text`, `origin_clinic_id → clinics?`|U(user) when set, K(origin_clinic,status)|One own profile per linked principal. Dependent or provisional profiles need a verified grant or origin clinic respectively. Claim only after proof and reviewed merge.|
|`patient_delegations` · Family booking authority|I / I|`patient_id → patients`, `delegate_id → users`, `authority text`, `rights jsonb`, `evidence_file_id → files`, `valid_from timestamptz`, `expires_at timestamptz`, `revoked_at timestamptz?`|U(patient,delegate,valid_from), K(delegate,expires_at)|Require evidence review, minimum rights and finite term. Recheck on every read and write. Revoke immediately.|
|`clinic_patients` · Clinic-visible patient directory|C / I|`patient_id → patients`, `local_ref text`, `display_name text`, `phone text?`, `status text`, `first_seen timestamptz`|U(patient), U(local_ref), K(phone)|Provisional → verified or archived. Require authorized relationship before linking. Never search global contact details from this record.|
|`consents` · Purpose-specific evidence|X / A|`patient_id → patients`, `actor_id → users`, `purpose text`, `policy_version text`, `decision text`, `effective_at timestamptz`, `proof_digest text`|U(patient,purpose,effective_at), K(actor,effective_at)|Append grants and withdrawals, evaluate latest applicable version. Platform scope only for platform purpose.|
|`privacy_requests` · Export, correction, erasure|X / A|`user_id → users`, `patient_id → patients?`, `kind text`, `status text`, `due_at timestamptz`, `verified_at timestamptz?`, `result_file_id → files?`, `closed_at timestamptz?`|K(user,status), K(status,due_at)|Verify authority then process or document exception. Expire generated download independently. No cross-scope result.|
|`support_grants` · Time-limited support access|C / A|`user_id → users`, `ticket_id → support_tickets`, `approver_id → users`, `scope jsonb`, `expires_at timestamptz`, `revoked_at timestamptz?`|U(ticket,user,expires_at), K(user,expires_at)|Independent approval, active scoped ticket, explicit fields and end time. Revoke at close.|

### Directory, verification and commercial offers

|Relation and purpose|Scope / retention|Fields|Additional keys|Validation and lifecycle|
|---|---|---|---|---|
|`governorates` · Egyptian search region|G / M|`code text`, `name_ar text`, `name_en text`, `active boolean`|U(code)|Stable official code. Hide inactive regions from new listings.|
|`areas` · Dependent locality|G / M|`governorate_id → governorates`, `code text`, `name_ar text`, `name_en text`, `active boolean`|U(governorate,code), K(name_ar)|Enforce parent, retire by mapping replacement.|
|`clinics` · Independent tenant root|T / M|`slug text`, `legal_name text`, `name_ar text`, `name_en text`, `public_profile jsonb`, `booking_policy jsonb`, `status text`, `policy_version integer`|U(slug), K(status)|Draft → review → active (approved) ↔ suspended → archived. Publish approved fields only. Never reassign slug without review.|
|`branches` · Place, contact and clock|C / M|`area_id → areas`, `code text`, `name_ar text`, `name_en text`, `address jsonb`, `public_phone text`, `tz text`, `lat numeric(9,6)?`, `lon numeric(9,6)?`, `status text`|U(code), K(area,status)|Valid IANA zone, Egypt default Africa/Cairo, both coordinates in range or both absent. Close to new bookings before retirement.|
|`doctors` · Verified professional identity|I / I|`user_id → users`, `name_ar text`, `name_en text`, `aliases text[]`, `license_digest text`, `issuer text`, `photo_id → files?`, `profile jsonb`, `status text`, `gender text?`|U(user), U(issuer,license_digest), K(status,name_ar), K(status,name_en)|One global scheduling identity per verified person. Resolve multiple licenses by verification. Names never keys. Optional published gender code. Pending → verified ↔ suspended → retired.|
|`verifications` · Clinic or professional review|X / A|`doctor_id → doctors?`, `file_id → files`, `reviewer_id → users?`, `status text`, `reason_code text?`, `submitted_at timestamptz`, `decided_at timestamptz?`, `expires_at timestamptz?`|K(status,submitted_at), K(doctor,expires_at)|Exactly one of clinic or global doctor. Match evidence scope. Independent review → approved, declined or expired. Store history per attempt.|
|`doctor_branches` · Practice assignment|B / M|`doctor_id → doctors`, `membership_id → clinic_memberships`, `active_from date`, `active_until date?`, `status text`|U(branch,doctor,active_from), X(branch,doctor,date period)|Match doctor principal and member, role at branch and verification. End dates block new scheduling.|
|`specializations` · Specialty taxonomy|G / M|`code text`, `name_ar text`, `name_en text`, `active boolean`|U(code)|Map translated labels to stable codes. Retire without deleting old associations.|
|`doctor_specializations` · Approved doctor specialties|G / M|`doctor_id → doctors`, `specialization_id → specializations`, `is_primary boolean`, `verified_at timestamptz?`|U(doctor,specialization), U(doctor) where primary|At most one primary. Publish verified links only. Remove from public results on revocation.|
|`doctor_qualifications` · Professional credentials|I / D|`doctor_id → doctors`, `title text`, `institution text`, `year integer`, `file_id → files?`, `status text`|U(doctor,title,institution,year), K(doctor,status)|No future award. Publish reviewed description only, never source file. Withdraw on expiry.|
|`insurance_providers` · Payer directory|G / M|`code text`, `name_ar text`, `name_en text`, `active boolean`|U(code)|Approved code and translations. Retire listing.|
|`branch_insurance` · Accepted payer at location|B / M|`provider_id → insurance_providers`, `valid_from date`, `valid_until date?`, `terms text`|U(branch,provider,valid_from), X(branch,provider,date period)|Current acceptance only. No guarantee of individual coverage. End before change.|
|`consultation_types` · Visit type and channel|G / M|`code text`, `labels jsonb`, `channel text`, `active boolean`, `default_minutes integer?`|U(code)|Validate visit, follow-up and channel codes. Disable remote mode until approved.|
|`services` · Bookable offering|B / M|`doctor_branch_id → doctor_branches`, `consultation_type_id → consultation_types`, `labels jsonb`, `minutes integer`, `buffer_before integer`, `buffer_after integer`, `active boolean`|U(doctor_branch,consultation_type) while active, K(branch,active)|Duration 1–1440 minutes and buffers ≥ 0. Replace material versions and regenerate only open slots.|
|`pricing` · Effective service fee|B / F|`service_id → services`, `amount_minor bigint`, `currency char(3)`, `valid_from timestamptz`, `valid_until timestamptz?`|U(service,valid_from), X(service,period)|One published price per instant. Close validity when superseded. Never edit monetary values in place.|

### Schedules, reservations and operational state

|Relation and purpose|Scope / retention|Fields|Additional keys|Validation and lifecycle|
|---|---|---|---|---|
|`working_hours` · Weekly local recurrence|B / M|`doctor_branch_id → doctor_branches`, `weekday integer`, `opens time`, `closes time`, `valid_from date`, `valid_until date?`|U(doctor_branch,weekday,opens,valid_from), K(branch,weekday)|ISO weekday 1–7. Split overnight and reject overlapping windows within effective dates. Retire by end date.|
|`schedule_exceptions` · Holiday, override or emergency|B / B|`doctor_branch_id → doctor_branches?`, `starts_at timestamptz`, `ends_at timestamptz`, `kind text`, `reason_code text`, `created_by → users`|K(branch,starts_at), K(doctor_branch,starts_at)|Null assignment applies to entire branch. Closures dominate openings. Record resolution of impacted bookings before archive.|
|`appointment_slots` · Immutable dated offer|B / B|`doctor_id → doctors`, `doctor_branch_id → doctor_branches`, `service_id → services`, `starts_at timestamptz`, `ends_at timestamptz`, `busy_from timestamptz`, `busy_until timestamptz`, `tz text`, `status text`, `schedule_revision integer`|U(service,starts_at,schedule_revision), U(service,starts_at) while open, global K(doctor,starts_at), K(branch,status,starts_at), global X for open windows below|Validate assignment, service, zone and duration. Open → withdrawn or elapsed. Occupancy derived separately. Never reuse an ID after generation.|
|`appointments` · Reservation and price snapshot|B / B|`slot_id → appointment_slots`, `doctor_id → doctors`, `patient_id → patients`, `service_id → services`, `pricing_id → pricing?`, `actor_id → users?`, `starts_at timestamptz`, `ends_at timestamptz`, `busy_from timestamptz`, `busy_until timestamptz`, `tz text`, `amount_minor bigint?`, `currency char(3)?`, `policy_version integer`, `source text`, `status text`, `hold_expires_at timestamptz?`, `previous_id → appointments?`, `price_version integer?`, `quote_expires_at timestamptz?`|U(previous) when set, U(slot) while blocking, K(patient,starts_at), K(branch,starts_at,status), K(status,hold_expires_at), X global below|Composite slot and clinic-patient match. Snapshot mandatory except documented legacy unknowns. Only held rows have an expiry. State machine below.|
|`appointment_history` · Visit transition ledger|B / B|`appointment_id → appointments`, `sequence integer`, `from_status text?`, `to_status text`, `actor_id → users?`, `reason_code text`, `request_id text`|U(appointment,sequence), K(request_id)|Append every transition atomically including initial status. Sequence increases by one. Preserve prior state and attribution.|
|`waiting_lists` · Opt-in slot matching|B / B|`patient_id → patients`, `service_id → services`, `earliest timestamptz`, `latest timestamptz`, `priority integer`, `status text`, `offered_slot_id → appointment_slots?`, `offer_until timestamptz?`, `offered_at timestamptz?`|U(patient,service) while live, K(service,status,priority,created_at)|Earliest before latest. Queued → offered → accepted, expired or declined. Offer alone never reserves capacity. Cancel on opt-out.|
|`queue_entries` · Daily pseudonymous queue|B / B|`appointment_id → appointments`, `doctor_id → doctors`, `local_day date`, `number integer`, `status text`, `called_at timestamptz?`, `served_at timestamptz?`, `estimated_at timestamptz?`|U(appointment), U(branch,doctor,local_day,number), K(branch,local_day,status)|Issue positive number atomically upon check-in. Waiting → called → serving → done or left. Publish only approved queue data.|
|`favorites` · Patient saved doctors|I / I|`patient_id → patients`, `doctor_id → doctors`|U(patient,doctor)|Owner controlled. Delete on removal or account erasure.|
|`reviews` · Verified patient feedback|B / B|`appointment_id → appointments`, `stars integer`, `body text`, `status text`, `published_at timestamptz?`|U(appointment), K(status,published_at)|Completed visit, verified beneficiary, 1–5 stars, moderated → published or hidden. Resolve doctor and patient through appointment.|
|`moderation_cases` · Report and adjudication|B / A|`review_id → reviews`, `reporter_id → users?`, `reviewer_id → users?`, `reason_code text`, `status text`, `decision_at timestamptz?`|K(review,status), K(status,created_at)|Pending → upheld, dismissed or appealed. Require reviewer for decision. Retain reason without copying text.|

### Billing, cash and subscriptions

|Relation and purpose|Scope / retention|Fields|Additional keys|Validation and lifecycle|
|---|---|---|---|---|
|`subscription_plans` · Versioned tier catalog|G / M|`code text`, `revision integer`, `cycle text`, `amount_minor bigint`, `currency char(3)`, `limits jsonb`, `entitlements jsonb`, `active boolean`|U(code,revision,cycle)|Validated limits and feature names. Retire revision from sales while retaining existing terms.|
|`subscriptions` · Clinic commercial terms|C / F|`plan_id → subscription_plans`, `next_plan_id → subscription_plans?`, `period_start timestamptz`, `period_end timestamptz`, `grace_until timestamptz?`, `status text`, `provider_ref text?`, `trial_end timestamptz?`, `cancel_at timestamptz?`|U(clinic) while current, K(status,period_end)|Nonoverlapping current terms. Trial → active → past due → grace → restricted or cancelled. New period row on renewal. Preserve billing history.|
|`invoices` · Clinic service or plan charge|C / F|`branch_id → branches?`, `appointment_id → appointments?`, `subscription_id → subscriptions?`, `number text`, `amount_minor bigint`, `currency char(3)`, `status text`, `issued_at timestamptz`, `due_at timestamptz`|U(number), K(status,due_at), K(branch,issued_at)|Exactly one source. Require matching branch for appointment only. Issued → paid or void. Preserve original and record adjustments separately.|
|`checkout_sessions` · External checkout cursor|C / J|`invoice_id → invoices`, `provider text`, `reference text`, `amount_minor bigint`, `currency char(3)`, `expires_at timestamptz`, `status text`|global U(provider,reference), K(invoice,status)|Bound to invoice balance. Open → completed or expired. Never retain card details. Keep reconciliation reference in payments.|
|`payments` · Deposit, settlement and receipt|C / F|`invoice_id → invoices`, `checkout_id → checkout_sessions?`, `collected_by → users?`, `method text`, `provider text`, `reference text`, `amount_minor bigint`, `currency char(3)`, `status text`, `captured_at timestamptz?`, `receipt_no text?`|global U(provider,reference), U(receipt_no) where set, K(invoice,status), K(captured_at)|Positive amount in invoice currency. Pending → authorized → captured or failed. Require collector and unique reference for cash. Never erase failed attempts.|
|`refunds` · Return of captured funds|C / F|`payment_id → payments`, `requested_by → users?`, `provider text`, `reference text`, `amount_minor bigint`, `currency char(3)`, `reason_code text`, `status text`, `settled_at timestamptz?`, `invoice_adjustment_no text?`|global U(provider,reference), K(payment,status)|Lock parent. Positive, cumulative reserved plus settled ≤ captured. Requested → processing → settled or failed. Append correction on dispute.|
|`expenses` · Operational outflow|B / F|`category text`, `actor_id → users`, `amount_minor bigint`, `currency char(3)`, `spent_at timestamptz`, `file_id → files?`, `status text`, `method text`|K(branch,spent_at), K(category,spent_at)|Positive approved category. Draft → posted or void with audit. No silent changes after posting.|
|`reconciliations` · Daily drawer close|B / F|`local_day date`, `closed_by → users`, `expected_minor bigint`, `actual_minor bigint`, `currency char(3)`, `status text`, `reason text?`|U(branch,local_day,currency), K(status,local_day)|Sum captured cash minus settled cash refunds and posted cash outflows. Require reason and approval for variance. Lock after close.|

### Delivery, receptionist, retrieval and support

|Relation and purpose|Scope / retention|Fields|Additional keys|Validation and lifecycle|
|---|---|---|---|---|
|`notification_preferences` · Channel and purpose choices|X / I|`user_id → users`, `purpose text`, `channel text`, `enabled boolean`, `locale text`, `quiet_hours jsonb?`, `endpoint_ref text?`, `verified_at timestamptz?`|U(clinic,user,purpose,channel) nulls equal|Validate channel ownership and quiet hours. Apply most restrictive opt-out. Remove endpoint binding on logout where appropriate.|
|`notifications` · Per-recipient delivery|X / J|`user_id → users?`, `clinic_patient_id → clinic_patients?`, `appointment_id → appointments?`, `channel text`, `template text`, `read_at timestamptz?`, `dedupe_key text`, `deliver_at timestamptz`, `status text`, `attempts integer`, `provider_ref text?`|U(clinic,dedupe_key) nulls equal, K(status,deliver_at), K(user,created_at)|Exactly one authorized recipient. Queued → delivered, skipped or exhausted after bounded retries. Suppress obsolete reminders.|
|`receptionist_configs` · Approved AI behavior|C / M|`branch_id → branches?`, `revision integer`, `languages text[]`, `policy jsonb`, `knowledge_base_id → knowledge_bases`, `model_key text`, `handoff_target text`, `enabled boolean`, `approved_by → users?`|U(clinic,branch,revision) nulls equal, U(clinic,branch) nulls equal when enabled|One active version per scope, explicit fallback to approved clinic default. Validate safe settings. Disable superseded versions.|
|`knowledge_bases` · Clinic source collection|C / M|`name text`, `locale text`, `active_revision integer?`, `status text`, `published_at timestamptz?`|U(name,locale), K(status)|Draft → published → withdrawn. Switch revision atomically after review and indexing.|
|`knowledge_documents` · Versioned FAQ and policies|C / D|`knowledge_base_id → knowledge_bases`, `file_id → files?`, `revision integer`, `source_key text`, `content text`, `checksum text`, `approved_by → users?`, `published_at timestamptz?`, `expires_at timestamptz?`, `status text`, `branch_id → branches?`, `audience text`, `valid_from timestamptz?`|U(knowledge_base,revision,source_key), K(status,expires_at)|Require reviewed text, source provenance and approver before publication. Withdraw stale material. Remove derived chunks.|
|`knowledge_chunks` · Search passages|C / D|`document_id → knowledge_documents`, `ordinal integer`, `body text`, `model_key text`, `embedding vector(d)?`, `chunker_version text`, `source_digest text`|U(document,ordinal,model_key), K(document,model_key), GIN lexical terms|Validate dimensions per model, language and publication. Rebuild on content change. Purge on withdrawal.|
|`conversations` · Single clinic thread|C / H|`branch_id → branches?`, `user_id → users`, `patient_id → patients?`, `locale text`, `title text`, `status text`, `last_active_at timestamptz`, `closed_at timestamptz?`, `draft jsonb?`, `draft_expires_at timestamptz?`|K(user,last_active_at), K(status,closed_at)|Active → handed off or closed. No scope changes. Expire state with session and start a new thread on switch.|
|`messages` · Ordered transcript|C / H|`conversation_id → conversations`, `sequence integer`, `role text`, `body text`, `client_ref text?`, `source_refs jsonb?`|U(conversation,sequence), U(conversation,client_ref) where set|Allowlisted roles, bounded redacted content, revision-scoped citations. Append once and purge with parent.|
|`pending_actions` · Specific confirmation intent|B / S|`conversation_id → conversations`, `session_id → sessions`, `actor_id → users`, `patient_id → patients`, `operation text`, `appointment_id → appointments?`, `slot_id → appointment_slots?`, `payload_digest text?`, `expected_version integer`, `expires_at timestamptz`, `status text`, `outcome_ref text?`, `pricing_id → pricing?`, `price_version integer?`, `policy_version integer`, `quote jsonb?`, `conversation_version integer`|U(conversation) while pending or processing, K(status,expires_at)|Book needs target, cancel needs owner booking, move needs both. Bind frozen quote and policy. Pending → processing → executed or failed, or expire or cancel before claim. No direct authority.|
|`ai_usage` · Cost and quota events|C / R|`request_id text`, `call_index integer`, `model_key text`, `input_tokens integer`, `output_tokens integer`, `cost_micros bigint`, `currency char(3)`, `latency_ms integer`, `result text`, `embedding_units integer`, `rate_version text`, `region text`|U(request_id,call_index), K(created_at,model_key)|No patient, prompt or conversation identifiers in retained aggregate. Nonnegative counts. Roll up and purge raw request links.|
|`support_tickets` · Handoff, complaint and help|X / B|`branch_id → branches?`, `conversation_id → conversations?`, `opened_by → users?`, `assigned_to → users?`, `kind text`, `summary text`, `status text`, `due_at timestamptz`, `closed_at timestamptz?`|K(status,due_at), K(assigned_to,status), K(conversation)|Handoff needs clinic context. Pending → acknowledged → resolved, or cancel before resolution. Redact synopsis and detach expired conversation.|
|`ticket_replies` · Case correspondence|X / B|`ticket_id → support_tickets`, `author_id → users`, `sequence integer`, `audience text`, `body text`|U(ticket,sequence), K(author,created_at)|Inherit exact ticket scope. Append bounded redacted replies. Separate internal and requester visibility. Purge with case.|
|`files` · Private object metadata|X / D|`owner_id → users`, `object_key text`, `purpose text`, `mime text`, `bytes bigint`, `digest text`, `scan_state text`, `expires_at timestamptz?`, `purged_at timestamptz?`|global U(object_key), K(owner,purpose), K(scan_state,expires_at)|Quarantine → scanned → accepted or rejected. Bind owner and scope. Delete object copies and renditions, retain only necessary tombstone.|

### Control plane and asynchronous work

|Relation and purpose|Scope / retention|Fields|Additional keys|Validation and lifecycle|
|---|---|---|---|---|
|`feature_flags` · Controlled rollout|X / M|`key text`, `enabled boolean`, `audience jsonb`, `expires_at timestamptz?`, `changed_by → users`|U(clinic,key) nulls equal, K(expires_at)|Platform kill switch wins. Never override permission or plan ceiling. Remove expired experiments.|
|`audit_logs` · Append-only access history|X / A|`actor_id → users?`, `branch_id → branches?`, `request_id text`, `action text`, `resource_type text`, `resource_id uuid?`, `result text`, `reason_code text?`|K(request_id), K(actor,created_at), K(resource_type,resource_id)|Opaque historical reference. Append minimal structured facts and protect integrity. Seal before archival.|
|`outbox_events` · Committed integration work|X / J|`kind text`, `aggregate_id uuid`, `aggregate_version integer`, `event_key text`, `payload jsonb`, `status text`, `attempts integer`, `available_at timestamptz`, `lease_until timestamptz?`, `lease_owner uuid?`, `schema_revision integer`, `request_id text`|U(clinic,event_key) nulls equal, K(status,available_at)|Versioned reference payload. Ready → leased → published or dead. Recover expired leases and replay by event ID.|
|`inbox_events` · Provider or worker deduplication|X / J|`source text`, `event_key text`, `digest text`, `status text`, `received_at timestamptz`, `processed_at timestamptz?`, `schema_revision integer`|global U(source,event_key), K(status,received_at)|Validate source and resolve scope before delivery. Reject digest mismatch. Preserve outcome through replay window.|
|`idempotency_keys` · Replay-safe command result|X / J|`actor_id → users`, `operation text`, `key_digest text`, `request_digest text`, `resource_id uuid?`, `status_code integer?`, `result jsonb?`, `expires_at timestamptz`|U(clinic,actor,operation,key_digest) nulls equal, K(expires_at)|Claim and finish in transaction. Match normalized arguments, branch and patient. Reauthorize on replay. Keep minimal result ≥24 hours.|
|`usage_buckets` · Hard quota reservations|C / R|`metric text`, `period_start timestamptz`, `period_end timestamptz`, `approved_limit bigint?`, `override_until timestamptz?`, `reserved bigint`, `consumed bigint`|U(metric,period_start), K(period_end)|Atomic reserve against current entitlement, settle or release by event key. Keep aggregates only.|
|`integration_links` · Approved external connection|X / I|`user_id → users?`, `branch_id → branches?`, `provider text`, `remote_ref text`, `secret_ref text`, `scopes text[]`, `status text`, `expires_at timestamptz?`|U(clinic,user,branch,provider,remote_ref) nulls equal, K(status,expires_at)|Require verified binding and minimum scopes. Revoke tokens on unlink or membership end. Destroy vault entry.|
|`retention_rules` · Approved retention schedules|X / M|`class text`, `purpose text`, `days integer?`, `disposition text`, `approved_by → users`, `valid_from timestamptz`, `valid_until timestamptz?`|U(clinic,class,purpose,valid_from) nulls equal, K(valid_until)|Reject overlapping effective rules. Unresolved class blocks ingestion. Replace after privacy approval.|
|`legal_holds` · Scoped preservation exceptions|X / A|`resource_type text`, `resource_id uuid`, `authority_ref text`, `authorized_by → users`, `review_at timestamptz`, `released_at timestamptz?`|K(resource_type,resource_id), K(review_at)|Validate live scoped target on creation. Suspend only covered purge and reassess at review. Log release.|

## Database authority and boundaries

1. **Tenant context.** Validate the authenticated principal, requested clinic, branch, current membership, role grants, consent and resource relationship at the server. Bind a transaction-local context after validation. Use non-owner application roles without BYPASSRLS. Enable and force row-level security (RLS) on scoped tables, including child and join tables. Apply both visibility and write checks. Deny missing, stale and contradictory contexts. Keep migration, backup, projection and runtime privileges separate. [PostgreSQL row security](https://www.postgresql.org/docs/current/ddl-rowsecurity.html) explains ownership exceptions and why relational integrity errors can reveal otherwise hidden records. Suppress constraint details in public failures.
2. **Workplace projection.** The [first feature](../../specs/001-isolate-clinic-access/spec.md) reads a narrow self-membership projection for `/me/workplaces` with permitted role codes, clinic and branch IDs and bilingual labels. The branch roster uses `clinic_memberships.display_name` and its clinic-scoped public_staff_ref plus only role labels authorized there. No email, other appointments or other branch assignments. Recheck live authority on every request, even for a previously listed branch. On required audit failure, withhold private results. Audit denials outside rolled-back write transactions, using opaque references for untrusted resource IDs.
3. **Integrity.** Every same-tenant link uses the matching composite FK, even when IDs are globally unique. Include branch for child-to-branch-parent links. Verify user against membership and professional assignment with compound uniqueness and FK pairs, and patient against (clinic_id, patient_id) in clinic_patients for scoped operations. Validate appointment, slot and offering as one consistent tuple. Enforce parent and version identity for history, payment and queue rows. An authorization projection may join across approved identities, never grant arbitrary access to global people. The patient dashboard resolves only self or authorized delegation, selecting safe fields across clinics through that purpose-bound path. Separate published directory data from raw tenant tables.
4. **Derived records.** LangGraph checkpoints are disposable under a tenant, patient, principal and conversation binding. If enabled, isolate them through a scoped store and purge with chat. Never restore authority from a checkpoint. Knowledge search starts from active clinic, approved revision, allowed branch and locale. Use an exact scoped scan first. Introduce pgvector only after evaluation, with `vector(d)` fixed per embedding model deployment. Before that, omit the vector column and keep approved lexical search. Ensure stale embeddings cannot be queried even while rebuilding.
5. **Side effects.** Write appointment, its history, idempotency result, required audit and outbox event in one transaction. Workers recheck context, deduplicate with inbox records and use stable provider keys. Reconcile ambiguous provider results before retry. Treat webhooks as provider evidence only after authentication, invoice mapping and amount checks. Lock invoice before accepting payment, lock captured payment before refund. Unique references and aggregate checks prevent duplicate postings. A late payment cannot reclaim a released slot. Route it to reconciliation and refund review.
6. **Lifecycle.** Purge by dependency order. Scrub retained shells where facts need keys, anonymize actor references where approved and detach optional links before removing ephemeral payloads. Hold narrowly targeted records separately. Propagate erasure to caches, object versions, indexes, backups on expiry and restored copies before traffic. Privacy and retention rules remain enforceable with AI offline.

## Scheduling rules

### From local hours to inventory

* Resolve a weekly recurrence in branch-local calendar dates (IANA `Africa/Cairo` by default), respecting assignment, valid service periods, exceptions, labor buffers and an explicit travel allowance where needed. Prioritize emergency closure, ordinary closure or holiday, approved extra hours, then weekly hours. Do not add fixed UTC offsets or assume 24 hours per local day. Reject nonexistent local times. Require explicit offset choice for ambiguous ones and round-trip the chosen instant.
* Serialize schedule publication per global doctor using a narrow scheduling operation. Check recurring windows against all active assignments over their shared effective dates, including changed offsets. Publish only a finite rolling horizon, proposed 60 days, and repeat validation as it advances. If future recurrence cannot be resolved, withhold those dates until resolved. Reject overlapping work across locations. Expose unavailable intervals without disclosing the other practice. A doctor may see own workplaces through authorized scopes.
* An open slot is a candidate. Alternatives within a branch can share time, for example a short follow-up and long new consultation. For open inventory, exclude equal global doctor and overlapping busy range where branch IDs differ. No second open revision of the same offering and start instant. Withdraw stale offers in the same transaction as schedule publication. Check existing blocking appointments even if their original slots have since been withdrawn. Require every busy interval to cover the entire visit with before and after buffers. All slots and facts use positive half-open intervals.
* For availability, subtract every blocking busy range before showing a candidate. A caller can only see approved doctor-service alternatives. Cross-tenant overlap checks return a yes/no answer through a restricted database operation with fixed resource resolution and no caller-supplied predicate. Normal application access remains scoped. Revalidate on write against the primary.

### Serialization and races

|Step|Transaction contract|
|---|---|
|1. Authorize and deduplicate|Validate principal and effective access, claim the scoped idempotency key and normalized request digest. Replays return the authorized original result. A changed payload with the same key fails. A lost connection requires lookup with the same key.|
|2. Lock and recheck|Use one lock order for all writers, including emergency changes and expiry workers. Lock affected doctor coordination rows in UUID order, then slots and existing appointments in UUID order. Lock and verify relevant grants, quote and pending action before consuming. Bound lock waits and retry only transient failures with unchanged key. No model calls, payment calls or network delivery under lock.|
|3. Expire stale claims|Use current database wall clock after waits. Mark overdue held rows expired with history and outbox before testing capacity. A scoped caller never receives another tenant's record. A dedicated expiry process handles foreign rows. If cleanup cannot finish, return temporary unavailability. Never use a time-dependent partial-index predicate.|
|4. Validate offer|Check open status, assignment, current schedule, future start, patient authority, localized quote, matching service and effective pricing at booking, and cancellation or move policy. Bind pricing ID, version, currency, amount, policy version, slot version and immutable IDs to confirmation. Changed terms require a fresh acceptance. Never infer money from a model or a missing legacy field.|
|5. Protect capacity|A unique blocking slot and a global GiST exclusion on doctor equality and overlapping `tstzrange(busy_from,busy_until,'[)')` apply to held, confirmed, checked_in and in_service rows. No clinic key in the global exclusion. Require btree_gist support, verify on the selected PostgreSQL version and keep these rows in one constraint domain. See [PostgreSQL range constraints](https://www.postgresql.org/docs/current/rangetypes.html).|
|6. Commit|Write facts and associated records together. Handle exclusion or live-slot collisions as generic unavailable responses without revealing identity or location. Only a committed result authorizes success. A failed commit leaves no notification. Reacquire and revalidate on bounded retries.|

Do not shard appointment authority by clinic. If scaling demands partitioning later, route all bookings for a global doctor to a single authoritative allocation domain and prove equivalent exclusion under reschedule and failover before partitioning. Partition append-only history or metrics first.

### Transitions and exceptional cases

```mermaid
stateDiagram-v2
  [*] --> held : optional capacity hold
  [*] --> confirmed : explicit acceptance
  held --> confirmed : before expiry
  held --> expired : deadline
  held --> cancelled : release
  confirmed --> checked_in
  confirmed --> cancelled
  confirmed --> no_show
  confirmed --> rescheduled : atomic successor
  checked_in --> in_service
  checked_in --> cancelled : authorized exception
  in_service --> completed
  completed --> [*]
  cancelled --> [*]
  expired --> [*]
  no_show --> [*]
  rescheduled --> [*]
```

* A manual or assisted booking can confirm directly. An optional held appointment occupies capacity until the earlier of five minutes and start time. A pending action is a separate single-use intent, expiring within five minutes and no later than an associated hold, session or quote. Validate exact operation, subject, clinic, branch, immutable targets, digest and version. Decline, interruption or context switch invalidates the intent and releases any associated hold. Expiry never cancels a confirmed booking.
* Move a confirmed appointment by locking original and target, verifying ownership, rejecting identical targets, marking original rescheduled and inserting the successor with previous_id in the same transaction. If any step fails, roll back everything including prior capacity release. No orphan successor, second successor or irreversible external operation. Reprice with explicit acceptance. Keep the original amount and invoice for reconciliation. Pilot moves stay with the same branch, doctor and service. If later enabled, cross-branch succession requires a clinic-scoped previous_id reference, authorization at both branches and explicit acceptance. A cross-clinic transfer requires independent authorization and a separate booking, never a tenant change on an existing appointment.
* No-show requires a passed attendance cutoff. Staff may cancel a checked-in visit only with an audited exception before service. A started visit ends through completion with an operational reason if interrupted. Never reopen elapsed capacity or offer the past through early checkout. Delays extending beyond scheduled occupancy prompt conflict handling and patient notification.
* Emergency closure first blocks all affected inventory and new writes under the scheduling lock. Enumerate affected rows, issue deduplicated cancellations or supervised alternatives, resolve checked-in patients with staff and leave started visits under human management. Reconcile released slots, refunds, queue changes and notifications by count. A branch remains closed until explicitly reopened.

## Required proofs

Test with the actual runtime database role, two clinics, two identical doctor names, a shared doctor, two independent connections and opposing branch permissions. Assert zero leaked rows or counts, a single winner per overlap, successful adjacent non-overlapping visits, no duplicate history or charge on replay and original booking intact on every failed move. Include revoke-while-waiting, closure races, clock changes, reused pooled connections, expired actions, inactive revisions, worker redelivery and one provider outage. Document evidence under the [test strategy](TESTING_STRATEGY.md).

## Complete relationship diagram

All 72 persistent relations are included. Edge labels give the referencing column in the right-hand relation. Dotted lines indicate independent primary keys. Crow’s feet show maximum cardinality over history. Role, branch and time-dependent restrictions are in the dictionary. Event and audit references are opaque historical IDs, not live foreign keys.

```mermaid
erDiagram
  users
  roles
  permissions
  role_permissions
  clinic_memberships
  user_roles
  invitations
  sessions
  auth_challenges
  auth_factors
  login_throttles
  patients
  patient_delegations
  clinic_patients
  consents
  privacy_requests
  support_grants
  governorates
  areas
  clinics
  branches
  doctors
  verifications
  doctor_branches
  specializations
  doctor_specializations
  doctor_qualifications
  insurance_providers
  branch_insurance
  consultation_types
  services
  pricing
  working_hours
  schedule_exceptions
  appointment_slots
  appointments
  appointment_history
  waiting_lists
  queue_entries
  favorites
  reviews
  moderation_cases
  subscription_plans
  subscriptions
  invoices
  checkout_sessions
  payments
  refunds
  expenses
  reconciliations
  notification_preferences
  notifications
  receptionist_configs
  knowledge_bases
  knowledge_documents
  knowledge_chunks
  conversations
  messages
  pending_actions
  ai_usage
  support_tickets
  ticket_replies
  files
  feature_flags
  audit_logs
  outbox_events
  inbox_events
  idempotency_keys
  usage_buckets
  integration_links
  retention_rules
  legal_holds
  roles ||..o{ role_permissions : "role_id"
  permissions ||..o{ role_permissions : "permission_id"
  clinics ||..o{ clinic_memberships : "clinic_id"
  users ||..o{ clinic_memberships : "user_id"
  clinics |o..o{ user_roles : "clinic_id"
  users ||..o{ user_roles : "user_id"
  roles ||..o{ user_roles : "role_id"
  clinic_memberships |o..o{ user_roles : "membership_id"
  branches |o..o{ user_roles : "branch_id"
  users ||..o{ user_roles : "granted_by"
  clinics ||..o{ invitations : "clinic_id"
  roles ||..o{ invitations : "role_id"
  branches |o..o{ invitations : "branch_id"
  users ||..o{ invitations : "invited_by"
  users ||..o{ sessions : "user_id"
  users ||..o{ auth_challenges : "user_id"
  users ||..o{ auth_factors : "user_id"
  users |o..o| patients : "user_id"
  clinics |o..o{ patients : "origin_clinic_id"
  patients ||..o{ patient_delegations : "patient_id"
  users ||..o{ patient_delegations : "delegate_id"
  files ||..o{ patient_delegations : "evidence_file_id"
  clinics ||..o{ clinic_patients : "clinic_id"
  patients ||..o{ clinic_patients : "patient_id"
  clinics |o..o{ consents : "clinic_id"
  patients ||..o{ consents : "patient_id"
  users ||..o{ consents : "actor_id"
  clinics |o..o{ privacy_requests : "clinic_id"
  users ||..o{ privacy_requests : "user_id"
  patients |o..o{ privacy_requests : "patient_id"
  files |o..o{ privacy_requests : "result_file_id"
  clinics ||..o{ support_grants : "clinic_id"
  users ||..o{ support_grants : "user_id"
  support_tickets ||..o{ support_grants : "ticket_id"
  users ||..o{ support_grants : "approver_id"
  governorates ||..o{ areas : "governorate_id"
  clinics ||..o{ branches : "clinic_id"
  areas ||..o{ branches : "area_id"
  users ||..o| doctors : "user_id"
  files |o..o{ doctors : "photo_id"
  clinics |o..o{ verifications : "clinic_id"
  doctors |o..o{ verifications : "doctor_id"
  files ||..o{ verifications : "file_id"
  users |o..o{ verifications : "reviewer_id"
  clinics ||..o{ doctor_branches : "clinic_id"
  branches ||..o{ doctor_branches : "branch_id"
  doctors ||..o{ doctor_branches : "doctor_id"
  clinic_memberships ||..o{ doctor_branches : "membership_id"
  doctors ||..o{ doctor_specializations : "doctor_id"
  specializations ||..o{ doctor_specializations : "specialization_id"
  doctors ||..o{ doctor_qualifications : "doctor_id"
  files |o..o{ doctor_qualifications : "file_id"
  clinics ||..o{ branch_insurance : "clinic_id"
  branches ||..o{ branch_insurance : "branch_id"
  insurance_providers ||..o{ branch_insurance : "provider_id"
  clinics ||..o{ services : "clinic_id"
  branches ||..o{ services : "branch_id"
  doctor_branches ||..o{ services : "doctor_branch_id"
  consultation_types ||..o{ services : "consultation_type_id"
  clinics ||..o{ pricing : "clinic_id"
  branches ||..o{ pricing : "branch_id"
  services ||..o{ pricing : "service_id"
  clinics ||..o{ working_hours : "clinic_id"
  branches ||..o{ working_hours : "branch_id"
  doctor_branches ||..o{ working_hours : "doctor_branch_id"
  clinics ||..o{ schedule_exceptions : "clinic_id"
  branches ||..o{ schedule_exceptions : "branch_id"
  doctor_branches |o..o{ schedule_exceptions : "doctor_branch_id"
  users ||..o{ schedule_exceptions : "created_by"
  clinics ||..o{ appointment_slots : "clinic_id"
  branches ||..o{ appointment_slots : "branch_id"
  doctors ||..o{ appointment_slots : "doctor_id"
  doctor_branches ||..o{ appointment_slots : "doctor_branch_id"
  services ||..o{ appointment_slots : "service_id"
  clinics ||..o{ appointments : "clinic_id"
  branches ||..o{ appointments : "branch_id"
  appointment_slots ||..o{ appointments : "slot_id"
  doctors ||..o{ appointments : "doctor_id"
  patients ||..o{ appointments : "patient_id"
  services ||..o{ appointments : "service_id"
  pricing |o..o{ appointments : "pricing_id"
  users |o..o{ appointments : "actor_id"
  appointments |o..o| appointments : "previous_id"
  clinics ||..o{ appointment_history : "clinic_id"
  branches ||..o{ appointment_history : "branch_id"
  appointments ||..o{ appointment_history : "appointment_id"
  users |o..o{ appointment_history : "actor_id"
  clinics ||..o{ waiting_lists : "clinic_id"
  branches ||..o{ waiting_lists : "branch_id"
  patients ||..o{ waiting_lists : "patient_id"
  services ||..o{ waiting_lists : "service_id"
  appointment_slots |o..o{ waiting_lists : "offered_slot_id"
  clinics ||..o{ queue_entries : "clinic_id"
  branches ||..o{ queue_entries : "branch_id"
  appointments ||..o| queue_entries : "appointment_id"
  doctors ||..o{ queue_entries : "doctor_id"
  patients ||..o{ favorites : "patient_id"
  doctors ||..o{ favorites : "doctor_id"
  clinics ||..o{ reviews : "clinic_id"
  branches ||..o{ reviews : "branch_id"
  appointments ||..o| reviews : "appointment_id"
  clinics ||..o{ moderation_cases : "clinic_id"
  branches ||..o{ moderation_cases : "branch_id"
  reviews ||..o{ moderation_cases : "review_id"
  users |o..o{ moderation_cases : "reporter_id"
  users |o..o{ moderation_cases : "reviewer_id"
  clinics ||..o{ subscriptions : "clinic_id"
  subscription_plans ||..o{ subscriptions : "plan_id"
  subscription_plans |o..o{ subscriptions : "next_plan_id"
  clinics ||..o{ invoices : "clinic_id"
  branches |o..o{ invoices : "branch_id"
  appointments |o..o{ invoices : "appointment_id"
  subscriptions |o..o{ invoices : "subscription_id"
  clinics ||..o{ checkout_sessions : "clinic_id"
  invoices ||..o{ checkout_sessions : "invoice_id"
  clinics ||..o{ payments : "clinic_id"
  invoices ||..o{ payments : "invoice_id"
  checkout_sessions |o..o{ payments : "checkout_id"
  users |o..o{ payments : "collected_by"
  clinics ||..o{ refunds : "clinic_id"
  payments ||..o{ refunds : "payment_id"
  users |o..o{ refunds : "requested_by"
  clinics ||..o{ expenses : "clinic_id"
  branches ||..o{ expenses : "branch_id"
  users ||..o{ expenses : "actor_id"
  files |o..o{ expenses : "file_id"
  clinics ||..o{ reconciliations : "clinic_id"
  branches ||..o{ reconciliations : "branch_id"
  users ||..o{ reconciliations : "closed_by"
  clinics |o..o{ notification_preferences : "clinic_id"
  users ||..o{ notification_preferences : "user_id"
  clinics |o..o{ notifications : "clinic_id"
  users |o..o{ notifications : "user_id"
  clinic_patients |o..o{ notifications : "clinic_patient_id"
  appointments |o..o{ notifications : "appointment_id"
  clinics ||..o{ receptionist_configs : "clinic_id"
  branches |o..o{ receptionist_configs : "branch_id"
  knowledge_bases ||..o{ receptionist_configs : "knowledge_base_id"
  users |o..o{ receptionist_configs : "approved_by"
  clinics ||..o{ knowledge_bases : "clinic_id"
  clinics ||..o{ knowledge_documents : "clinic_id"
  knowledge_bases ||..o{ knowledge_documents : "knowledge_base_id"
  files |o..o{ knowledge_documents : "file_id"
  users |o..o{ knowledge_documents : "approved_by"
  branches |o..o{ knowledge_documents : "branch_id"
  clinics ||..o{ knowledge_chunks : "clinic_id"
  knowledge_documents ||..o{ knowledge_chunks : "document_id"
  clinics ||..o{ conversations : "clinic_id"
  branches |o..o{ conversations : "branch_id"
  users ||..o{ conversations : "user_id"
  patients |o..o{ conversations : "patient_id"
  clinics ||..o{ messages : "clinic_id"
  conversations ||..o{ messages : "conversation_id"
  clinics ||..o{ pending_actions : "clinic_id"
  branches ||..o{ pending_actions : "branch_id"
  conversations ||..o{ pending_actions : "conversation_id"
  sessions ||..o{ pending_actions : "session_id"
  users ||..o{ pending_actions : "actor_id"
  patients ||..o{ pending_actions : "patient_id"
  appointments |o..o{ pending_actions : "appointment_id"
  appointment_slots |o..o{ pending_actions : "slot_id"
  pricing |o..o{ pending_actions : "pricing_id"
  clinics ||..o{ ai_usage : "clinic_id"
  clinics |o..o{ support_tickets : "clinic_id"
  branches |o..o{ support_tickets : "branch_id"
  conversations |o..o{ support_tickets : "conversation_id"
  users |o..o{ support_tickets : "opened_by"
  users |o..o{ support_tickets : "assigned_to"
  clinics |o..o{ ticket_replies : "clinic_id"
  support_tickets ||..o{ ticket_replies : "ticket_id"
  users ||..o{ ticket_replies : "author_id"
  clinics |o..o{ files : "clinic_id"
  users ||..o{ files : "owner_id"
  clinics |o..o{ feature_flags : "clinic_id"
  users ||..o{ feature_flags : "changed_by"
  clinics |o..o{ audit_logs : "clinic_id"
  users |o..o{ audit_logs : "actor_id"
  branches |o..o{ audit_logs : "branch_id"
  clinics |o..o{ outbox_events : "clinic_id"
  clinics |o..o{ inbox_events : "clinic_id"
  clinics |o..o{ idempotency_keys : "clinic_id"
  users ||..o{ idempotency_keys : "actor_id"
  clinics ||..o{ usage_buckets : "clinic_id"
  clinics |o..o{ integration_links : "clinic_id"
  users |o..o{ integration_links : "user_id"
  branches |o..o{ integration_links : "branch_id"
  clinics |o..o{ retention_rules : "clinic_id"
  users ||..o{ retention_rules : "approved_by"
  clinics |o..o{ legal_holds : "clinic_id"
  users ||..o{ legal_holds : "authorized_by"
```
