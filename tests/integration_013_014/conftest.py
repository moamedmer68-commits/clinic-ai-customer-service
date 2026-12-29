import pytest

from tests.ground_clinic_reception.conftest import assistant_env  # noqa: F401
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres  # noqa: F401


@pytest.fixture
def integrated_reception(monkeypatch, request):
    monkeypatch.setenv("SUPPORT_GOVERNANCE_ENABLED", "true")
    env, data, tomorrow = request.getfixturevalue("assistant_env")
    assert env.app.state.support_governance is not None
    assert env.app.state.provider_catalog is not None
    return env, data, tomorrow
