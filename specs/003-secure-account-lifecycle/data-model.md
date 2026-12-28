# Phase 1 model · 003 · Secure account lifecycle

Unique normalized login email, non-unique phone. Consume reset and bump auth_version atomically, revoke prior sessions and invalidate challenges. Proposed reset lifetime 15 minutes. Proposed idle/absolute ceilings are 30 min/12 h patient and 15 min/8 h privileged.

## Relevant records and relationships

The [dictionary](../../docs/master/DATABASE_DESIGN.md) governs types and relationships. These are dependencies and projections, not permission to create or read entire tables. Inherit UUID, creation time and mutable revision. T is tenant root, C requires clinic, B adds matching branch, I is personal, G restricted shared and X explicitly dual. Validate composite parent keys. A missing scope never permits a tenant read. The second code names the dictionary retention class.

| Record | Scope / retention | Fields and links | Keys | Rules and transitions |
| --- | --- | --- | --- | --- |
| `users` · Login principal | I / I | `display_name text`, `email text?`, `phone text?`, `password_hash text?`, `locale text`, `status text`, `auth_version integer`, `verified_at timestamptz?` | U(email) where set, K(phone), K(status) | Normalized unique email for email login. Validate E.164 phone but never assume exclusive family use. Automatic activation for new patients, preserved pending review for unresolved legacy cases. Active ↔ suspended → erased with credentials removed. |
| `patients` · Person receiving care | I / I | `user_id → users?`, `display_name text`, `birth_date date?`, `status text`, `origin_clinic_id → clinics?` | U(user) when set, K(origin_clinic,status) | One own profile per linked principal. Dependent or provisional profiles need a verified grant or origin clinic respectively. Claim only after proof and reviewed merge. |
| `sessions` · Revocable login | I / S | `user_id → users`, `token_digest text?`, `auth_version integer`, `device_label text?`, `mfa_at timestamptz?`, `last_seen_at timestamptz`, `expires_at timestamptz`, `revoked_at timestamptz?` | U(token_digest), K(user,expires_at) | Rotate on privilege change. Reject stale version, idle, expired or revoked. |
| `auth_challenges` · Reset, verify and step up | I / S | `user_id → users`, `kind text`, `digest text?`, `attempts integer`, `expires_at timestamptz`, `used_at timestamptz?` | U(digest), K(user,kind,expires_at) | Single purpose and use, bounded attempts. Revoke prior outstanding challenge on success. |
| `auth_factors` · Enrolled MFA devices | I / I | `user_id → users`, `kind text`, `credential_ref text`, `confirmed_at timestamptz?`, `revoked_at timestamptz?` | U(credential_ref), K(user,kind) | Opaque key vault reference or public credential identifier. Verify before activation. Destroy secret on removal. |
| `login_throttles` · Shared abuse windows | G / S | `bucket_digest text`, `window_start timestamptz`, `attempts integer`, `blocked_until timestamptz?` | U(bucket_digest,window_start), K(blocked_until) | Bounded buckets, attempts ≥ 0. Expire after window and lock end. |
| `consents` · Purpose-specific evidence | X / A | `patient_id → patients`, `actor_id → users`, `purpose text`, `policy_version text`, `decision text`, `effective_at timestamptz`, `proof_digest text` | U(patient,purpose,effective_at), K(actor,effective_at) | Append grants and withdrawals, evaluate latest applicable version. Platform scope only for platform purpose. |
| `audit_logs` · Append-only access history | X / A | `actor_id → users?`, `branch_id → branches?`, `request_id text`, `action text`, `resource_type text`, `resource_id uuid?`, `result text`, `reason_code text?` | K(request_id), K(actor,created_at), K(resource_type,resource_id) | Opaque historical reference. Append minimal structured facts and protect integrity. Seal before archival. |

## Verification boundary

Use the same phone with two accounts, replay a reset concurrently and open the old cookie on a second replica. Compare neutral replies, verify revocation, then exercise password change, factor loss and a missing delivery provider without issuing a bypass. Keep fixtures synthetic. Apply approved retention and hold decisions to evidence and derivatives. No migration is authorised.
