from fastapi.testclient import TestClient
from langchain_core.messages import HumanMessage

from main import create_app
from support.handoff import create_handoff_case


def test_staff_handoff_api_is_authorized_and_preserves_lifecycle(monkeypatch, tmp_path):
    monkeypatch.setenv("STAFF_REVIEW_TOKEN", "synthetic-staff-token")
    monkeypatch.setenv("PATIENT_DATABASE_URL", "sqlite:///" + (tmp_path / "accounts.sqlite3").as_posix())
    monkeypatch.setenv("HANDOFF_DB_PATH", str(tmp_path / "handoffs.sqlite3"))
    monkeypatch.setenv("CHECKPOINT_DB_PATH", str(tmp_path / "checkpoints.sqlite3"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    case = create_handoff_case(
        [HumanMessage(content="Please contact support at demo@example.test.")],
        "human_requested", thread_ref="synthetic-thread",
    )
    headers = {"X-Staff-Review-Key": "synthetic-staff-token"}
    url = "/staff/handoffs/" + case["case_id"]
    with TestClient(create_app()) as client:
        assert client.get("/staff/handoffs").status_code == 401
        assert client.get(url).status_code == 401
        assert client.patch(url, json={"status": "acknowledged"}).status_code == 401
        items = client.get("/staff/handoffs", headers=headers).json()["items"]
        assert len(items) == 1
        assert items[0]["case_id"] == case["case_id"]
        assert "thread_ref" not in items[0]
        assert "demo@example.test" not in items[0]["summary"]
        assert client.patch(url, headers=headers, json={"status": "resolved"}).status_code == 409
        assert client.patch(url, headers=headers, json={"status": "acknowledged"}).status_code == 200
        assert client.patch(url, headers=headers, json={"status": "resolved"}).status_code == 200
        assert client.get(url, headers=headers).json()["case"]["status"] == "resolved"
        assert client.get("/staff/handoffs", headers=headers).json()["items"] == []
        assert client.patch(url, headers=headers, json={"status": "acknowledged"}).status_code == 409
        assert client.get("/staff/handoffs/missing", headers=headers).status_code == 404
        monkeypatch.setenv("STAFF_REVIEW_TOKEN", "")
        assert client.get("/staff/handoffs", headers=headers).status_code == 503


def test_staff_console_assets_are_local_and_fail_closed(monkeypatch, tmp_path):
    monkeypatch.setenv("PATIENT_DATABASE_URL", "sqlite:///" + (tmp_path / "accounts.sqlite3").as_posix())
    monkeypatch.setenv("HANDOFF_DB_PATH", str(tmp_path / "handoffs.sqlite3"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("STAFF_REVIEW_TOKEN", "")
    with TestClient(create_app()) as client:
        assert client.get("/staff/console").status_code == 503
        monkeypatch.setenv("STAFF_REVIEW_TOKEN", "synthetic-key-not-in-page")
        response = client.get("/staff/console")
        assert response.status_code == 200
        assert "Support desk" in response.text
        assert "synthetic-key-not-in-page" not in response.text
        assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
        assert response.headers["cache-control"] == "no-store"
        assert client.get("/staff/console/console.js").status_code == 200
        assert client.get("/staff/console/console.css").status_code == 200
        assert client.get("/staff/console/unknown").status_code == 404
        assert client.get("/staff/handoffs").status_code == 401
