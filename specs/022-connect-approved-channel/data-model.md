# Phase 1 model · 022 · Connect one approved channel

Store vault references only. Unique link per binding including null scopes. Inbox uniqueness is source plus event key. Match digest for replay, quarantine collisions and retain minimal receipt through the agreed window. Disable on expiry, membership loss or disconnect. Keep operational and identity scopes separate.

## Relevant records and relationships

The [dictionary](../../docs/master/DATABASE_DESIGN.md) governs types and relationships. These are dependencies and projections, not permission to create or read entire tables. Inherit UUID, creation time and mutable revision. T is tenant root, C requires clinic, B adds matching branch, I is personal, G restricted shared and X explicitly dual. Validate composite parent keys. A missing scope never permits a tenant read. The second code names the dictionary retention class.

| Record | Scope / retention | Fields and links | Keys | Rules and transitions |
| --- | --- | --- | --- | --- |
| `integration_links` · Approved external connection | X / I | `user_id → users?`, `branch_id → branches?`, `provider text`, `remote_ref text`, `secret_ref text`, `scopes text[]`, `status text`, `expires_at timestamptz?` | U(clinic,user,branch,provider,remote_ref) nulls equal, K(status,expires_at) | Require verified binding and minimum scopes. Revoke tokens on unlink or membership end. Destroy vault entry. |
| `inbox_events` · Provider or worker deduplication | X / J | `source text`, `event_key text`, `digest text`, `status text`, `received_at timestamptz`, `processed_at timestamptz?`, `schema_revision integer` | global U(source,event_key), K(status,received_at) | Validate source and resolve scope before delivery. Reject digest mismatch. Preserve outcome through replay window. |
| `outbox_events` · Committed integration work | X / J | `kind text`, `aggregate_id uuid`, `aggregate_version integer`, `event_key text`, `payload jsonb`, `status text`, `attempts integer`, `available_at timestamptz`, `lease_until timestamptz?`, `lease_owner uuid?`, `schema_revision integer`, `request_id text` | U(clinic,event_key) nulls equal, K(status,available_at) | Versioned reference payload. Ready → leased → published or dead. Recover expired leases and replay by event ID. |
| `consents` · Purpose-specific evidence | X / A | `patient_id → patients`, `actor_id → users`, `purpose text`, `policy_version text`, `decision text`, `effective_at timestamptz`, `proof_digest text` | U(patient,purpose,effective_at), K(actor,effective_at) | Append grants and withdrawals, evaluate latest applicable version. Platform scope only for platform purpose. |
| `files` · Private object metadata | X / D | `owner_id → users`, `object_key text`, `purpose text`, `mime text`, `bytes bigint`, `digest text`, `scan_state text`, `expires_at timestamptz?`, `purged_at timestamptz?` | global U(object_key), K(owner,purpose), K(scan_state,expires_at) | Quarantine → scanned → accepted or rejected. Bind owner and scope. Delete object copies and renditions, retain only necessary tombstone. |
| `audit_logs` · Append-only access history | X / A | `actor_id → users?`, `branch_id → branches?`, `request_id text`, `action text`, `resource_type text`, `resource_id uuid?`, `result text`, `reason_code text?` | K(request_id), K(actor,created_at), K(resource_type,resource_id) | Opaque historical reference. Append minimal structured facts and protect integrity. Seal before archival. |

## Verification boundary

Use one sandbox fixture, resend an identical and altered event, disconnect during a paused worker and attempt a cross-clinic replay. Verify revocation in the vault, deletion receipts, field allowlist and unaffected manual workflows. Apply the selected portfolio row as an additional gate. Keep fixtures synthetic. Apply approved retention and hold decisions to evidence and derivatives. No migration is authorised.
