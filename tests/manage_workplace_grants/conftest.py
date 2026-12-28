"""Named synthetic staff and offline mailbox on the restricted PostgreSQL harness."""

from dataclasses import dataclass, field
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from clinic_platform.identity.sessions import SESSION_COOKIE
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN, identity_postgres, migrate


@dataclass(frozen=True)
class Staff:
    id: UUID
    email: str
    token: str
    csrf: str


@dataclass
class Mailbox:
    available: bool = True
    messages: list[tuple[str, str, int]] = field(default_factory=list)

    def deliver(self, email: str, proof: str, lifetime: int) -> None:
        if not self.available or not email.endswith("@example.invalid"):
            raise RuntimeError("Synthetic delivery unavailable")
        self.messages.append((email, proof, lifetime))

    def latest(self, recipient: Staff) -> str:
        return next(proof for email, proof, _ in reversed(self.messages) if email == recipient.email)


@dataclass
class Workplace:
    db: object
    staff: dict[str, Staff]
    clinic: UUID
    other_clinic: UUID
    east: UUID
    west: UUID
    other_east: UUID
    grants: dict[tuple[str, UUID], tuple[UUID, UUID]]
    mailbox: Mailbox
    app: object

    def call(self, method, route, actor, *, data=None, key=None, headers=None):
        staff = self.staff[actor]
        request_headers = {
            "Origin": TRUSTED_ORIGIN,
            "X-CSRF-Token": staff.csrf,
            "Idempotency-Key": key or uuid4().hex,
            **(headers or {}),
        }
        with_client = TestClient(self.app, base_url=TRUSTED_ORIGIN)
        try:
            with_client.cookies.set(SESSION_COOKIE, staff.token, domain="app.caredesk.example")
            return with_client.request(method, f"/api/v1{route}", json=data, headers=request_headers)
        finally:
            with_client.close()

    @property
    def invitations(self):
        return f"/clinics/{self.clinic}/invitations"

    @property
    def members(self):
        return f"/clinics/{self.clinic}/members"

    def invite(self, actor="owner", recipient="invitee", *, role="receptionist", branch="east", resend=False, key=None):
        return self.call("POST", self.invitations, actor, data={
            "recipient_email": self.staff[recipient].email,
            "role": role,
            "branch_id": str(getattr(self, branch)) if branch else None,
            "resend": resend,
        }, key=key)


def _seed(postgres):
    staff = {}
    roles = {}
    grants = {}
    with postgres.writer.begin() as db:
        roster = db.scalar(text("INSERT INTO permissions (code, scope) VALUES ('roster.read', 'clinic') RETURNING id"))
        for code in ("clinic_owner", "clinic_manager", "receptionist", "doctor", "accountant"):
            roles[code] = db.scalar(text("""
                INSERT INTO roles (code, scope, labels)
                VALUES (:code, 'clinic', jsonb_build_object('en', CAST(:label AS text), 'ar', 'دور')) RETURNING id
            """), {"code": code, "label": code})
            db.execute(text("""
                INSERT INTO role_permissions (role_id, permission_id, valid_from)
                VALUES (:role, :permission, statement_timestamp() - interval '1 minute')
            """), {"role": roles[code], "permission": roster})

        for name in ("owner", "reviewer", "manager", "invitee", "wrong", "unverified", "patient", "dual", "foreign"):
            email = f"{name}@example.invalid"
            audience = "patient" if name == "patient" else "staff"
            uid = db.scalar(text("""
                INSERT INTO users (status, display_name, email, audience, verified_at)
                VALUES ('active', :name, :email, :audience, statement_timestamp()) RETURNING id
            """), {"name": f"Synthetic {name}", "email": email, "audience": audience})
            staff[name] = Staff(uid, email, uuid4().hex, uuid4().hex)
            if name not in {"patient", "unverified"}:
                db.execute(text("""
                    INSERT INTO workplace_verified_recipients (user_id, email_digest) VALUES (:uid, :digest)
                """), {"uid": uid, "digest": token_digest(email)})
            db.execute(text("""
                INSERT INTO sessions (user_id, token_digest, auth_version, last_seen_at, expires_at, audience, mfa_at, csrf_digest)
                VALUES (:uid, :token, 1, statement_timestamp(), statement_timestamp() + interval '1 hour',
                    :audience, statement_timestamp(), :csrf)
            """), {"uid": uid, "audience": audience, "token": token_digest(staff[name].token),
                    "csrf": token_digest(staff[name].csrf)})

        def clinic(label):
            return db.scalar(text("""
                INSERT INTO clinics (name_en, name_ar, status) VALUES (:name, :name, 'active') RETURNING id
            """), {"name": label})

        def branch(clinic_id, label):
            return db.scalar(text("""
                INSERT INTO branches (clinic_id, name_en, name_ar, status)
                VALUES (:clinic, :name, :name, 'active') RETURNING id
            """), {"clinic": clinic_id, "name": label})

        a, b = clinic("Synthetic A"), clinic("Synthetic B")
        east, west, b_east = branch(a, "East"), branch(a, "West"), branch(b, "East")
        for name, clinic_id, branch_id, role in (
            ("owner", a, None, "clinic_owner"),
            ("reviewer", a, None, "clinic_owner"),
            ("manager", a, east, "clinic_manager"),
            ("dual", a, east, "receptionist"),
            ("dual", b, b_east, "receptionist"),
            ("foreign", b, None, "clinic_owner"),
        ):
            params = {"uid": staff[name].id, "clinic": clinic_id, "name": f"Synthetic {name}",
                      "role": roles[role], "branch": branch_id, "owner": staff["owner"].id}
            member = db.scalar(text("""
                INSERT INTO clinic_memberships (clinic_id, user_id, status, display_name)
                VALUES (:clinic, :uid, 'active', :name) RETURNING id
            """), params)
            grant = db.scalar(text("""
                INSERT INTO user_roles (user_id, role_id, clinic_id, membership_id, branch_id, granted_by)
                VALUES (:uid, :role, :clinic, :member, :branch, :owner) RETURNING id
            """), {**params, "member": member})
            grants[name, clinic_id] = member, grant
    return staff, a, b, east, west, b_east, grants


@pytest.fixture
def workplace(identity_postgres, monkeypatch):
    from main import create_app

    target = identity_postgres
    migrate(target, "upgrade", "003_workplace_grants")
    directory = _seed(target)
    legacy_url = target.migration.url.update_query_dict({"options": f"-c search_path={target.schema},pg_catalog"})
    monkeypatch.setenv("PATIENT_DATABASE_URL", legacy_url.render_as_string(hide_password=False))
    for prefix in ("ACCOUNT", "WORKPLACE"):
        monkeypatch.setenv(f"{prefix}_DATABASE_URL", target.runtime.url.render_as_string(hide_password=False))
        monkeypatch.setenv(f"{prefix}_DATABASE_SCHEMA", target.schema)
    monkeypatch.setenv("ACCOUNT_TRUSTED_ORIGINS", TRUSTED_ORIGIN)
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("WORKPLACE_DIRECTORY_ENABLED", "true")
    monkeypatch.setenv("WORKPLACE_GRANTS_ENABLED", "true")
    monkeypatch.setenv("WORKPLACE_CURSOR_KEY", "01" * 32)
    mailbox = Mailbox()
    app = create_app(workplace_invite_notifier=mailbox.deliver)
    with TestClient(app, base_url=TRUSTED_ORIGIN):
        assert app.state.workplace_grants is not None
        yield Workplace(target, *directory, mailbox, app)
