import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from langchain_core.messages import AIMessage, SystemMessage
from sqlalchemy import select

from patient_accounts import PatientChatMessage, PatientChatSession, PatientSession
from support.checkpointer import purge_checkpoints
from support.pending_actions import create_pending_action, get_pending_action
from tests.test_patient_accounts import _client, _patient_headers, _register
from utils.session import make_thread_id

BASE = "/patients/me/sessions"


class Graph:
    def __init__(self):
        self.keys = []

    def invoke(self, state, config):
        self.keys.append(config["configurable"]["thread_id"])
        return {"messages": [
            SystemMessage(content="internal"), AIMessage(content="previous"),
            AIMessage(content=[{"type": "text", "text": "Reply"}, {"type": "other", "text": "private"}])
        ]}


@pytest.fixture
def portal(monkeypatch, tmp_path):
    monkeypatch.setenv("CHECKPOINT_DATABASE_URL", "")
    monkeypatch.setenv("CHECKPOINT_DB_PATH", str(tmp_path / "graph.db"))
    monkeypatch.setenv("PENDING_ACTION_DATABASE_URL", "")
    monkeypatch.setenv("PENDING_ACTION_DB_PATH", str(tmp_path / "actions.db"))
    with _client(monkeypatch, tmp_path) as client:
        client.app.state.graph = Graph()
        yield client


def register(client, email="a@example.test"):
    body = _register(client, email).json()
    return _patient_headers(body["access_token"]), int(body["patient"]["patient_id"])


def send(client, user, sid, text="First question"):
    result = client.post("/patient/execute", headers=user[0], json={
        "session_id": sid, "messages": text, "id_number": user[1]})
    assert result.status_code == 200, result.text


def test_owned_history_and_continuation(portal):
    a, b = register(portal), register(portal, "b@example.test")
    send(portal, a, "shared")
    path = BASE + "/shared"
    assert portal.get(BASE, headers=b[0]).json()["sessions"] == []
    assert portal.get(path, headers=b[0]).status_code == 404
    assert portal.delete(path, headers=b[0]).status_code == 404
    send(portal, b, "shared", "Other question")
    send(portal, a, "another")
    send(portal, a, "shared", "Next question")
    keys = portal.app.state.graph.keys
    assert keys[0] == keys[3] == make_thread_id(a[1], "shared")
    assert len(set(keys)) == 3
    rows = portal.get(BASE, headers=a[0]).json()["sessions"]
    assert [r["session_id"] for r in rows] == ["shared", "another"]
    assert rows[0]["title"] == "First question"
    assert "messages" not in rows[0]
    messages = portal.get(path, headers=a[0]).json()["messages"]
    assert [m["content"] for m in messages] == ["First question", "Reply", "Next question", "Reply"]
    assert [m["role"] for m in messages] == ["user", "assistant"] * 2
    assert portal.get("/patients/me/export", headers=a[0]).json()["chat_session_count"] == 2
    assert portal.delete(path, headers=a[0]).status_code == 200
    assert portal.get(path, headers=a[0]).status_code == 404
    assert portal.get(path, headers=b[0]).json()["session"]["title"] == "Other question"


def test_live_sqlite_thread_and_reuse_after_delete(portal, tmp_path):
    from tests.test_memory import build_memory_graph

    user = register(portal)
    graph, connection = build_memory_graph(tmp_path / "graph.db")
    portal.app.state.graph = graph
    portal.app.state.checkpoint_connection = connection
    send(portal, user, "persistent", "Hello")
    send(portal, user, "persistent", "Continue")
    config = {"configurable": {"thread_id": make_thread_id(user[1], "persistent")}}
    assert len(graph.get_state(config).values["messages"]) == 4
    assert portal.delete(BASE + "/persistent", headers=user[0]).status_code == 200
    assert not graph.get_state(config).values
    send(portal, user, "persistent", "Fresh")
    assert len(graph.get_state(config).values["messages"]) == 2


def test_history_auth(portal):
    for method, path in [(portal.get, BASE), (portal.get, BASE + "/x"), (portal.delete, BASE + "/x")]:
        assert method(path).status_code == 401
    a = register(portal)
    portal.post("/patients/logout", headers=a[0])
    assert portal.get(BASE, headers=a[0]).status_code == 401
    b = register(portal, "b@example.test")
    with portal.app.state.patient_session_factory() as db:
        db.scalar(select(PatientSession).where(PatientSession.revoked_at.is_(None))).expires_at = (
            datetime.now(timezone.utc) - timedelta(hours=1))
        db.commit()
    assert portal.get(BASE, headers=b[0]).status_code == 401


def test_delete_without_graph(portal, tmp_path):
    a = register(portal)
    for sid in ("one", "two", "three"):
        send(portal, a, sid)
    keys = portal.app.state.graph.keys
    portal.app.state.graph = None
    # Neither the graph nor a checkpoint file is required.
    assert portal.delete(BASE + "/one", headers=a[0]).status_code == 200
    create_pending_action(keys[1], "book", {"doctor_name": "kevin anderson", "desired_date": "28-12-2026 10:00"})
    with sqlite3.connect(tmp_path / "graph.db") as db:
        for table in ("checkpoints", "writes"):
            db.execute(f"CREATE TABLE {table}(thread_id TEXT)")
            db.executemany(f"INSERT INTO {table} VALUES (?)", [(keys[1],), (keys[2],), ("other",)])
    assert portal.delete(BASE + "/two", headers=a[0]).status_code == 200
    assert get_pending_action(keys[1]) is None
    assert db.execute("SELECT thread_id FROM writes").fetchall() == [(keys[2],), ("other",)]
    assert portal.delete("/patients/me", headers=a[0]).status_code == 200
    for table in ("checkpoints", "writes"):
        assert db.execute(f"SELECT thread_id FROM {table}").fetchall() == [("other",)]
    db.close()
    with portal.app.state.patient_session_factory() as db:
        assert db.scalar(select(PatientChatSession)) is None
        assert db.scalar(select(PatientChatMessage)) is None


def test_uninitialized_checkpoint_schema(monkeypatch, tmp_path):
    path = tmp_path / "empty.db"
    path.touch()
    monkeypatch.setenv("CHECKPOINT_DATABASE_URL", "")
    monkeypatch.setenv("CHECKPOINT_DB_PATH", str(path))
    purge_checkpoints(["missing"])
