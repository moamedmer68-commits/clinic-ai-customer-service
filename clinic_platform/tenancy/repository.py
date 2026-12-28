"""Directory reads under the scoped PostgreSQL runtime role."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection


def workplaces(db: Connection, limit: int, after: tuple[UUID, ...]) -> list[dict]:
    rows = db.execute(text("""
        SELECT a.clinic_id, a.branch_id,
            jsonb_build_object('ar', c.name_ar, 'en', c.name_en) AS clinic_label,
            jsonb_build_object('ar', b.name_ar, 'en', b.name_en) AS branch_label,
            array_agg(DISTINCT r.code ORDER BY r.code) AS role_codes
        FROM directory_assignments() a
        JOIN clinics c ON c.id = a.clinic_id
        JOIN branches b ON (b.clinic_id, b.id) = (a.clinic_id, a.branch_id)
        JOIN roles r ON r.id = a.role_id
        WHERE CAST(:last_clinic AS uuid) IS NULL OR
            (a.clinic_id, a.branch_id) > (CAST(:last_clinic AS uuid), CAST(:last_branch AS uuid))
        GROUP BY a.clinic_id, a.branch_id, c.name_ar, c.name_en, b.name_ar, b.name_en
        ORDER BY a.clinic_id, a.branch_id
        LIMIT :limit
    """), {
        "last_clinic": after[0] if after else None, "last_branch": after[1] if after else None,
        "limit": limit,
    }).mappings()
    return [dict(row) for row in rows]


def roster(
    db: Connection, clinic_id: UUID, branch_id: UUID, limit: int, after: tuple[UUID, ...],
) -> tuple[dict, list[dict]] | None:
    selection = db.execute(text("""
        SELECT clinic_id, id AS branch_id, jsonb_build_object('ar', name_ar, 'en', name_en) AS branch_label
        FROM branches WHERE (clinic_id, id) = (:clinic_id, :branch_id)
    """), {"clinic_id": clinic_id, "branch_id": branch_id}).mappings().one_or_none()
    if selection is None:
        return None
    rows = db.execute(text("""
        SELECT m.public_staff_ref, m.display_name,
            jsonb_agg(jsonb_build_object('ar', r.labels->>'ar', 'en', r.labels->>'en')
                      ORDER BY r.code) AS role_labels
        FROM (SELECT DISTINCT membership_id, role_id FROM selected_roster()) a
        JOIN clinic_memberships m ON m.id = a.membership_id AND m.clinic_id = :clinic_id
        JOIN roles r ON r.id = a.role_id
        WHERE CAST(:last_staff AS uuid) IS NULL OR m.public_staff_ref > CAST(:last_staff AS uuid)
        GROUP BY m.public_staff_ref, m.display_name
        ORDER BY m.public_staff_ref
        LIMIT :limit
    """), {"clinic_id": clinic_id, "limit": limit, "last_staff": after[0] if after else None}).mappings()
    return dict(selection), [dict(row) for row in rows]
