"""Synthetic names, independent scopes and reviewed credential pairs."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import sessionmaker

from clinic_platform.audit.writer import audit_logs
from clinic_platform.identity.models import sessions, staff_links, users
from clinic_platform.identity.principal import resolve_principal
from clinic_platform.tenancy.models import branches, clinics, memberships, permissions, role_permissions, roles, user_roles
from support.staff_auth import StaffAccount, StaffSession, digest


def add(db, table, **values):
    return db.scalar(table.insert().values(**values).returning(table.c.id))


def seed_directory(postgres, monkeypatch):
    now = datetime.now(timezone.utc)
    shared_key = "synthetic_shared_key"
    monkeypatch.setenv("STAFF_REVIEW_TOKEN", shared_key)
    with postgres.migration.begin() as db:
        StaffAccount.__table__.create(db)
        StaffSession.__table__.create(db)
        reviewer = add(db, users, status="active")
        principals = {}
        tokens = {}
        for number, name in enumerate(("receptionist", "doctor", "admin", "unmapped", "suspended"), 1):
            token = f"synthetic_{name}_{uuid4().hex}"
            tokens[name] = token
            db.execute(StaffAccount.__table__.insert().values(
                id=number, username=name, role="admin" if name == "admin" else "viewer",
                password_salt="fixture", password_hash="fixture", active=True,
            ))
            db.execute(StaffSession.__table__.insert().values(
                token_hash=digest(token), account_id=number,
                expires_at=now + timedelta(hours=1), revoked=False,
            ))
            if name == "unmapped":
                continue
            actor = add(db, users, status="suspended" if name == "suspended" else "active")
            principals[name] = actor
            add(db, staff_links, legacy_staff_id=number, user_id=actor, reviewed_by=reviewer)
            add(db, sessions, user_id=actor, token_digest=digest(token), auth_version=1,
                last_seen_at=now, expires_at=now + timedelta(hours=1))
            if name in ("receptionist", "doctor"):
                second = f"synthetic_second_{name}_{uuid4().hex}"
                tokens[f"{name}_second"] = second
                db.execute(StaffSession.__table__.insert().values(
                    token_hash=digest(second), account_id=number,
                    expires_at=now + timedelta(hours=1), revoked=False,
                ))
                add(db, sessions, user_id=actor, token_digest=digest(second), auth_version=1,
                    last_seen_at=now, expires_at=now + timedelta(hours=1))
        clinic_ids, east_ids, west_ids = [], [], []
        for index in range(10):
            name = "Example Clinic" if index < 2 else f"Example Clinic {index + 1}"
            clinic_id = add(db, clinics, name_ar="عيادة المثال", name_en=name, status="active")
            clinic_ids.append(clinic_id)
            east_ids.append(add(db, branches, clinic_id=clinic_id, name_ar="شرق", name_en="East", status="active"))
            west_ids.append(add(db, branches, clinic_id=clinic_id, name_ar="غرب", name_en="West", status="active"))
        permission = add(db, permissions, code="roster.read", scope="clinic")
        role_ids = {}
        for code, ar, en in (
            ("receptionist", "موظف استقبال", "Receptionist"),
            ("clinic_manager", "مدير", "Manager"),
            ("doctor", "طبيب", "Doctor"),
            ("accountant", "محاسب", "Accountant"),
        ):
            role = add(db, roles, code=code, labels={"ar": ar, "en": en}, scope="clinic")
            role_ids[code] = role
            if code != "accountant":
                add(db, role_permissions, role_id=role, permission_id=permission, valid_from=now - timedelta(hours=1))

        grants = {}
        for name, index, branch, code in (
            ("receptionist", 0, east_ids[0], "receptionist"),
            ("doctor", 0, east_ids[0], "clinic_manager"),
            ("doctor", 1, east_ids[1], "doctor"),
            ("suspended", 0, west_ids[0], "receptionist"),
        ):
            actor = principals[name]
            clinic_id = clinic_ids[index]
            member = add(db, memberships, clinic_id=clinic_id, user_id=actor, status="active",
                         display_name="Synthetic Staff")
            grant = add(db, user_roles, user_id=actor, role_id=role_ids[code], clinic_id=clinic_id,
                        membership_id=member, branch_id=branch, granted_by=reviewer)
            add(db, audit_logs, actor_id=reviewer, clinic_id=clinic_id, branch_id=branch,
                request_id=f"seed-{name}-{index}", action="grant", resource_type="assignment",
                resource_id=grant, result="allow", reason_code="authorized")
            grants[name, index] = (member, grant)
    legacy_sessions = sessionmaker(postgres.migration, expire_on_commit=False)
    with postgres.runtime.begin() as db:
        receptionist = resolve_principal(db, legacy_sessions, tokens["receptionist"])
    assert receptionist is not None

    def expiring_extra_permission():
        from contextlib import contextmanager

        @contextmanager
        def grant():
            with postgres.writer.begin() as db:
                start = db.scalar(text("SELECT clock_timestamp()"))
                end = start + timedelta(seconds=1.5)
                role = role_ids["accountant"]
                member, _ = grants["receptionist", 0]
                add(db, role_permissions, role_id=role, permission_id=permission,
                    valid_from=start, valid_until=end)
                add(db, user_roles, user_id=receptionist.actor_id, role_id=role, clinic_id=clinic_ids[0],
                    membership_id=member, branch_id=east_ids[0], granted_by=reviewer)

            def wait_for_expiry():
                with postgres.writer.connect() as db:
                    db.execute(text("SELECT pg_sleep(GREATEST(0, extract(epoch FROM :end - clock_timestamp())))"),
                               {"end": end})

            yield wait_for_expiry

        return grant()

    return SimpleNamespace(
        postgres=postgres, clinic_a=clinic_ids[0], clinic_b=clinic_ids[1],
        a_east=east_ids[0], a_west=west_ids[0], b_east=east_ids[1],
        receptionist=receptionist, receptionist_token=tokens["receptionist"],
        receptionist_grant=grants["receptionist", 0][1], doctor_token=tokens["doctor"],
        receptionist_second=tokens["receptionist_second"], doctor_second=tokens["doctor_second"],
        clinician_id=principals["doctor"], clinic_ids=clinic_ids, east_ids=east_ids, west_ids=west_ids,
        reviewer_id=reviewer, role_ids=role_ids, permission_id=permission, grants=grants,
        admin_token=tokens["admin"], unmapped_token=tokens["unmapped"], shared_key=shared_key,
        legacy_sessions=legacy_sessions, expiring_extra_permission=expiring_extra_permission,
    )
