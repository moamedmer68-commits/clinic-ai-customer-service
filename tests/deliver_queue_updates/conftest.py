"""Feature 015 fixtures use isolated PostgreSQL and existing shift writers."""

import pytest

from tests.run_clinic_shift.conftest import clinic_shift_env, directory_env, identity_postgres, migrate  # noqa: F401


@pytest.fixture
def queue_env(monkeypatch, request):
    monkeypatch.setenv("QUEUE_UPDATES_ENABLED", "true")
    monkeypatch.setenv("PATIENT_PORTAL_ENABLED", "true")
    env, branches, day = request.getfixturevalue("clinic_shift_env")
    migrate(env.db, "upgrade", "013_deliver_queue_updates")
    return env, branches["a1_doc1"], day
