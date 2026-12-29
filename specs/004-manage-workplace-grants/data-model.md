# Phase 1 model · 004 · Manage workplace grants

Approved for local synthetic testing: 24-hour single use. Bind the invitation to an existing staff UUID and a digest of independently verified email ownership. Each branch role requires an explicit branch. Clinic-wide owner transfer requires distinct same-clinic approval and fresh MFA. An active clinic membership contributes only matching permissions there.

## Relevant records and relationships

The [dictionary](../../docs/master/DATABASE_DESIGN.md) governs types and relationships. These are dependencies and projections, not permission to create or read entire tables. Inherit UUID, creation time and mutable revision. T is tenant root, C requires clinic, B adds matching branch, I is personal, G restricted shared and X explicitly dual. Validate composite parent keys. A missing scope never permits a tenant read. The second code names the dictionary retention class.

| Record | Scope / retention | Fields and links | Keys | Rules and transitions |
| --- | --- | --- | --- | --- |
| `invitations` · One-use staff join | C / S | `email_digest text`, `token_digest text?`, `role_id → roles`, `branch_id → branches?`, `invited_by → users`, `expires_at timestamptz`, `accepted_at timestamptz?`, `revoked_at timestamptz?` | global U(token_digest) when set, K(email_digest,expires_at) | Require verified recipient, current inviter authority and compatible grant. Atomically accept once or expire. |
| `clinic_memberships` · Employment or owner link | C / I | `user_id → users`, `status text`, `joined_at timestamptz?`, `ended_at timestamptz?`, `auth_version integer`, `display_name text`, `public_staff_ref uuid` | U(user) while open, K(status), U(public_staff_ref) | Accepted invite or approved founder only. Invited → active ↔ suspended → revoked. Protect final active owner. |
| `roles` · Role dictionary | G / M | `code text`, `scope text`, `description text`, `enabled boolean`, `labels jsonb` | U(code) | Platform, clinic, patient scopes only. Retire after grants end. |
| `permissions` · Atomic capability | G / M | `code text`, `scope text`, `enabled boolean` | U(code) | Allowlisted operation plus resource scope. Retire closed. |
| `role_permissions` · Versioned grants | G / M | `role_id → roles`, `permission_id → permissions`, `valid_from timestamptz`, `valid_until timestamptz?` | U(role,permission,valid_from), X(role,permission,period) | Compatible scopes only. Close old grant before change. |
| `user_roles` · Many roles per user | X / I | `user_id → users`, `role_id → roles`, `membership_id → clinic_memberships?`, `branch_id → branches?`, `granted_by → users`, `revoked_at timestamptz?` | U(user,role,clinic,branch) nulls equal while live, K(membership,revoked_at) | Clinic grant requires membership for same user. Null branch means all permitted branches there. Platform and patient grants require both scope keys absent. Revoke and bump version. |
| `sessions` · Revocable login | I / S | `user_id → users`, `token_digest text?`, `auth_version integer`, `device_label text?`, `mfa_at timestamptz?`, `last_seen_at timestamptz`, `expires_at timestamptz`, `revoked_at timestamptz?` | U(token_digest), K(user,expires_at) | Rotate on privilege change. Reject stale version, idle, expired or revoked. |
| `audit_logs` · Append-only access history | X / A | `actor_id → users?`, `branch_id → branches?`, `request_id text`, `action text`, `resource_type text`, `resource_id uuid?`, `result text`, `reason_code text?` | K(request_id), K(actor,created_at), K(resource_type,resource_id) | Opaque historical reference. Append minimal structured facts and protect integrity. Seal before archival. |

## Verification boundary

Race two acceptances and revoke the inviter between issue and first use. Try peer-manager escalation, competing owner removals and a stale member page. Verify actor, reason and revision in audit after denial. The owner authorised reversible migration experiments on isolated synthetic infrastructure. Programme-level retention and hold decisions apply before real data use.
