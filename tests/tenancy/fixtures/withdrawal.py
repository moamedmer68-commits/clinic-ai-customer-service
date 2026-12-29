"""Fixture-only authority mutations, with durable evidence in the same transaction."""

from sqlalchemy import select, text, update

from clinic_platform.audit.writer import audit_logs
from clinic_platform.identity.models import sessions, staff_links, users
from clinic_platform.tenancy.models import clinics, memberships, roles, user_roles


def membership_state(directory, membership_id, state, request_id):
    action = {"active": "restoration", "suspended": "suspension", "revoked": "withdrawal"}[state]
    with directory.postgres.writer.begin() as db:
        clinic_id = db.scalar(select(memberships.c.clinic_id).where(memberships.c.id == membership_id))
        db.execute(select(clinics.c.id).where(clinics.c.id == clinic_id).with_for_update())
        member = db.execute(select(memberships).where(memberships.c.id == membership_id).with_for_update()).one()
        if (member.status, state) not in {
            ("active", "suspended"), ("active", "revoked"), ("suspended", "active"),
            ("suspended", "revoked"),
        }:
            raise ValueError("Invalid fixture membership transition")
        if member.status == "active" and db.scalar(text("""
            SELECT EXISTS (
                SELECT FROM user_roles g JOIN roles r ON r.id = g.role_id
                WHERE g.membership_id = :member AND r.code = 'clinic_owner'
                AND g.revoked_at IS NULL AND r.enabled
            ) AND NOT EXISTS (
                SELECT FROM user_roles g JOIN roles r ON r.id = g.role_id
                JOIN clinic_memberships m ON m.id = g.membership_id JOIN users u ON u.id = m.user_id
                WHERE m.clinic_id = :clinic AND m.id <> :member AND m.status = 'active'
                AND u.status = 'active' AND g.revoked_at IS NULL AND r.code = 'clinic_owner' AND r.enabled
            )
        """), {"clinic": clinic_id, "member": membership_id}):
            raise ValueError("Cannot withdraw the last active clinic owner")
        changed = db.execute(update(memberships).where(
            memberships.c.id == member.id, memberships.c.version == member.version,
        ).values(status=state, auth_version=member.auth_version + 1))
        assert changed.rowcount == 1
        if state == "revoked":
            db.execute(update(user_roles).where(
                user_roles.c.membership_id == member.id, user_roles.c.revoked_at.is_(None),
            ).values(revoked_at=text("clock_timestamp()")))
        _evidence(db, directory, request_id, action, member.id, member.clinic_id)


def new_manager_membership(directory, request_id):
    with directory.postgres.writer.begin() as db:
        member = db.scalar(memberships.insert().values(
            clinic_id=directory.clinic_a, user_id=directory.clinician_id,
            status="active", display_name="Synthetic Staff",
        ).returning(memberships.c.id))
        grant = db.scalar(user_roles.insert().values(
            user_id=directory.clinician_id, role_id=directory.role_ids["clinic_manager"],
            clinic_id=directory.clinic_a, branch_id=directory.a_east, membership_id=member,
            granted_by=directory.reviewer_id,
        ).returning(user_roles.c.id))
        _evidence(db, directory, request_id, "grant", grant, directory.clinic_a)
        return member


def revoke_link(directory, actor_id, request_id):
    with directory.postgres.writer.begin() as db:
        actor = db.execute(select(users).where(users.c.id == actor_id).with_for_update()).one()
        db.execute(update(users).where(users.c.id == actor.id, users.c.version == actor.version)
                   .values(auth_version=actor.auth_version + 1))
        db.execute(update(staff_links).where(staff_links.c.user_id == actor_id, staff_links.c.revoked_at.is_(None))
                   .values(revoked_at=text("clock_timestamp()")))
        db.execute(update(sessions).where(sessions.c.user_id == actor_id, sessions.c.revoked_at.is_(None))
                   .values(revoked_at=text("clock_timestamp()")))
        _evidence(db, directory, request_id, "withdrawal", actor_id)


def _evidence(db, directory, request_id, action, resource_id, clinic_id=None):
    db.execute(audit_logs.insert().values(
        actor_id=directory.reviewer_id, clinic_id=clinic_id, request_id=request_id,
        action=action, resource_type="assignment", resource_id=resource_id,
        result="allow", reason_code="authorized",
    ))
