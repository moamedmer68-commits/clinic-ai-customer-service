import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from clinic_platform.identity.principal import resolve_principal
from clinic_platform.tenancy.policy import authorize


def resolve(directory, token):
    with directory.postgres.runtime.begin() as db:
        return resolve_principal(db, directory.legacy_sessions, token)


def test_named_credential_required_and_global_roles_do_not_grant_access(directory):
    assert resolve(directory, directory.shared_key) is None
    assert resolve(directory, directory.unmapped_token) is None
    principal = resolve(directory, directory.admin_token)
    assert principal is not None
    with directory.postgres.runtime.begin() as db:
        assert authorize(db, principal, "roster", directory.clinic_a, directory.a_east) is None


@pytest.mark.parametrize("mutation", [
    "UPDATE staff_links SET revoked_at = now() WHERE user_id = :actor",
    "UPDATE sessions SET token_digest = repeat('a', 64) WHERE id = :session",
    "UPDATE sessions SET user_id = reviewed_by FROM staff_links WHERE sessions.user_id = :actor AND staff_links.user_id = :actor",
    "UPDATE sessions SET last_seen_at = now() - interval '16 minutes' WHERE user_id = :actor",
    "UPDATE users SET auth_version = auth_version + 1 WHERE id = :actor",
])
def test_projection_denies_stale_revoked_or_mismatched_pairs(directory, mutation):
    assert resolve(directory, directory.receptionist_token) is not None
    with directory.postgres.writer.begin() as db:
        db.execute(text(mutation), {
            "actor": directory.receptionist.actor_id, "session": directory.receptionist.session_id,
        })
    assert resolve(directory, directory.receptionist_token) is None


@pytest.mark.parametrize("duplicate_staff_id", [True, False])
def test_duplicate_or_conflicting_link_rejected(directory, duplicate_staff_id):
    columns = "legacy_staff_id, user_id, reviewed_by"
    values = (
        "legacy_staff_id, reviewed_by, user_id" if duplicate_staff_id
        else "legacy_staff_id + 1000, user_id, reviewed_by"
    )
    with pytest.raises(IntegrityError), directory.postgres.writer.begin() as db:
        db.execute(text(f"INSERT INTO staff_links ({columns}) SELECT {values} "
                        "FROM staff_links WHERE user_id = :actor"),
                   {"actor": directory.receptionist.actor_id})


def test_legacy_logout_revokes_current_access(directory):
    from support.staff_auth import revoke

    assert resolve(directory, directory.receptionist_token) is not None
    with directory.legacy_sessions() as db:
        assert revoke(db, directory.receptionist_token)
    assert resolve(directory, directory.receptionist_token) is None
