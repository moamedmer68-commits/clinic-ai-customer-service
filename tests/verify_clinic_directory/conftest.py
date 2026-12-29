"""Disposable PostgreSQL 16 fixtures for Feature 006 (Verify the clinic directory)."""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID, uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from clinic_platform.identity.crypto import token_digest
from clinic_platform.identity.sessions import SESSION_COOKIE
from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN, identity_postgres, migrate  # noqa: F401


@dataclass(frozen=True)
class Actor:
    id: UUID
    email: str
    audience: str
    token: str
    csrf: str


@dataclass
class DirectoryEnv:
    db: object
    actors: dict[str, Actor]
    roles: dict[str, UUID]
    app: object

    def call(self, method: str, route: str, actor: str | None = None, *, data=None, key=None, headers=None, locale="en-EG"):
        req_headers = {"Accept-Language": locale, **(headers or {})}
        if actor is not None:
            user = self.actors[actor]
            req_headers.setdefault("Origin", TRUSTED_ORIGIN)
            req_headers.setdefault("X-CSRF-Token", user.csrf)
            req_headers.setdefault("Idempotency-Key", key or uuid4().hex)
        client = TestClient(self.app, base_url=TRUSTED_ORIGIN)
        try:
            if actor is not None:
                client.cookies.set(SESSION_COOKIE, self.actors[actor].token, domain="app.caredesk.example")
            return client.request(method, f"/api/v1{route}", json=data, headers=req_headers)
        finally:
            client.close()

    def upload_accepted_file(self, actor: str, purpose: str, *, clinic_id: str | None = None) -> str:
        obj = f"synthetic/{purpose}/{uuid4().hex}.pdf"
        created = self.call("POST", "/files", actor, data={
            "clinic_id": clinic_id,
            "object_key": obj,
            "purpose": purpose,
            "mime": "image/png" if purpose == "doctor_portrait" else "application/pdf",
            "bytes": 2048,
            "digest": token_digest(obj),
        })
        assert created.status_code == 201, created.json()
        fid = created.json()["id"]
        s1 = self.call("POST", f"/files/{fid}/scan", actor, data={"scan_state": "scanned"})
        assert s1.status_code == 200, s1.json()
        s2 = self.call("POST", f"/files/{fid}/scan", actor, data={"scan_state": "accepted"})
        assert s2.status_code == 200, s2.json()
        return fid

    def seed_clinic_role(self, actor_name: str, clinic_id: str, role_code: str, branch_id: str | None = None) -> UUID:
        actor = self.actors[actor_name]
        with self.db.writer.begin() as db:
            db.execute(text("UPDATE users SET audience='staff' WHERE id=:id"), {"id": actor.id})
            db.execute(text("UPDATE sessions SET audience='staff' WHERE user_id=:id"), {"id": actor.id})
            mid = db.scalar(text("""
                SELECT id FROM clinic_memberships WHERE clinic_id=:c AND user_id=:u AND status <> 'revoked'
            """), {"c": clinic_id, "u": actor.id})
            if mid is None:
                mid = db.scalar(text("""
                    INSERT INTO clinic_memberships (clinic_id, user_id, status, display_name)
                    VALUES (:c, :u, 'active', :name) RETURNING id
                """), {"c": clinic_id, "u": actor.id, "name": f"Synthetic {actor_name}"})
            db.execute(text("""
                INSERT INTO user_roles (user_id, role_id, clinic_id, membership_id, branch_id, granted_by)
                VALUES (:u, :r, :c, :m, :b, :g)
            """), {
                "u": actor.id, "r": self.roles[role_code], "c": clinic_id,
                "m": mid, "b": branch_id, "g": self.actors["super_admin"].id,
            })
        return mid


def _seed(postgres):
    actors: dict[str, Actor] = {}
    roles: dict[str, UUID] = {}
    with postgres.writer.begin() as db:
        roster = db.scalar(text("SELECT id FROM permissions WHERE code = 'roster.read'"))
        if roster is None:
            roster = db.scalar(text("INSERT INTO permissions (code, scope) VALUES ('roster.read', 'clinic') RETURNING id"))
        for code, scope in (
            ("platform_super_admin", "platform"),
            ("clinic_owner", "clinic"),
            ("clinic_manager", "clinic"),
            ("doctor", "clinic"),
            ("receptionist", "clinic"),
        ):
            rid = db.scalar(text("""
                INSERT INTO roles (code, scope, labels)
                VALUES (:code, :scope, jsonb_build_object('en', CAST(:label AS text), 'ar', 'دور'))
                RETURNING id
            """), {"code": code, "scope": scope, "label": code})
            roles[code] = rid
            if scope == "clinic":
                db.execute(text("""
                    INSERT INTO role_permissions (role_id, permission_id, valid_from)
                    VALUES (:r, :p, statement_timestamp() - interval '1 minute')
                """), {"r": rid, "p": roster})

        specs = (
            ("founder", "patient"),
            ("owner_b", "patient"),
            ("super_admin", "platform"),
            ("affiliated_admin", "platform"),
            ("doctor_1", "staff"),
            ("doctor_2", "staff"),
            ("manager_a", "staff"),
            ("outsider", "staff"),
        )
        for name, audience in specs:
            email = f"{name}@example.invalid"
            uid = db.scalar(text("""
                INSERT INTO users (status, display_name, email, audience, verified_at)
                VALUES ('active', :name, :email, :audience, statement_timestamp()) RETURNING id
            """), {"name": f"Synthetic {name}", "email": email, "audience": audience})
            tok, csrf = uuid4().hex, uuid4().hex
            actors[name] = Actor(uid, email, audience, tok, csrf)
            db.execute(text("""
                INSERT INTO sessions (user_id, token_digest, auth_version, last_seen_at, expires_at, audience, mfa_at, csrf_digest)
                VALUES (:uid, :tok, 1, statement_timestamp(), statement_timestamp() + interval '1 hour',
                    :aud, statement_timestamp(), :csrf)
            """), {"uid": uid, "tok": token_digest(tok), "aud": audience, "csrf": token_digest(csrf)})

        for admin_name in ("super_admin", "affiliated_admin"):
            db.execute(text("""
                INSERT INTO user_roles (user_id, role_id, clinic_id, membership_id, branch_id, granted_by)
                VALUES (:uid, :role, NULL, NULL, NULL, :uid)
            """), {"uid": actors[admin_name].id, "role": roles["platform_super_admin"]})
    return actors, roles


@pytest.fixture
def directory_env(identity_postgres, monkeypatch):
    from main import create_app

    target = identity_postgres
    migrate(target, "upgrade", "004_verify_clinic_directory")
    actors, roles = _seed(target)
    legacy_url = target.migration.url.update_query_dict({"options": f"-c search_path={target.schema},pg_catalog"})
    monkeypatch.setenv("PATIENT_DATABASE_URL", legacy_url.render_as_string(hide_password=False))
    monkeypatch.setenv("ACCOUNT_DATABASE_URL", target.runtime.url.render_as_string(hide_password=False))
    monkeypatch.setenv("ACCOUNT_DATABASE_SCHEMA", target.schema)
    monkeypatch.setenv("ACCOUNT_TRUSTED_ORIGINS", TRUSTED_ORIGIN)
    monkeypatch.setenv("ACCOUNT_LIFECYCLE_ENABLED", "true")
    monkeypatch.setenv("CLINIC_DIRECTORY_ENABLED", "true")
    app = create_app()
    with TestClient(app, base_url=TRUSTED_ORIGIN):
        assert app.state.clinic_directory is not None
        yield DirectoryEnv(target, actors, roles, app)
