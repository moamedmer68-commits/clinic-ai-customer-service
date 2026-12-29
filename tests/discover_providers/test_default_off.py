import logging

from fastapi.testclient import TestClient

from clinic_platform.catalog.routes import CatalogAccessFilter


def test_routes_are_absent_by_default(monkeypatch):
    monkeypatch.delenv("PROVIDER_DISCOVERY_ENABLED", raising=False)
    from main import create_app

    app = create_app()
    assert TestClient(app).get("/api/v1/directory/doctors").status_code == 404
    assert not any((getattr(route, "path", "") or "").startswith("/api/v1/directory/") for route in app.routes)


def test_access_logs_do_not_expose_search_or_guessed_ids():
    record = logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', (
        "127.0.0.1", "GET", "/api/v1/directory/doctors/sensitive?q=private", "1.1", 404,
    ), None)
    assert CatalogAccessFilter().filter(record)
    assert "sensitive" not in record.getMessage() and "private" not in record.getMessage()
