"""Reuse the marked PostgreSQL 16 directory harness without sharing test state."""

from fastapi.testclient import TestClient
import pytest

from tests.secure_account_lifecycle.conftest import TRUSTED_ORIGIN, migrate
from tests.verify_clinic_directory.conftest import directory_env, identity_postgres  # noqa: F401


@pytest.fixture
def catalog_flag(monkeypatch):
    monkeypatch.setenv("PROVIDER_DISCOVERY_ENABLED", "true")
    monkeypatch.delenv("PROVIDER_DISCOVERY_APPROVED_ALIASES", raising=False)


@pytest.fixture
def catalog_env(catalog_flag, directory_env):
    migrate(directory_env.db, "upgrade", "005_discover_providers")
    assert directory_env.app.state.provider_catalog is not None
    yield directory_env, TestClient(directory_env.app, base_url=TRUSTED_ORIGIN)
