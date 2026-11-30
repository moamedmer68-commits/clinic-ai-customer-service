from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, HumanMessage
from langgraph.graph import END
import agent
import main
from tests.test_routing import FakeStructuredLLM
from tests.test_api import CheckpointingGraph
from support.pending_actions import build_prepare_tool, create_pending_action, get_pending_action
from utils.session import make_thread_id


@pytest.mark.parametrize("query", ["احجز مع دكتور jane smith يوم بكرة", "Book with Dr Smith on 12-12 at 10:00", "Book with Dr Smith on 31-02-2026 at 10:00", "Book with Dr Smith on 12-12-2026 at 10:00 or 13-12-2026 at 11:00"])
def test_incomplete_or_ambiguous_dates_never_reach_worker(query):
    result = agent.DoctorAppointmentAgent(FakeStructuredLLM("book")).supervisor_node({"messages":[HumanMessage(content=query)],"id_number":12345678})
    assert result.goto == END


def test_complete_arabic_date_routes_and_normalizes():
    query = "احجز مع دكتور jane smith يوم ١٢-١٢-٢٠٢٦ الساعة ١٠:٠٠"
    result = agent.DoctorAppointmentAgent(FakeStructuredLLM("book")).supervisor_node({"messages":[HumanMessage(content=query)],"id_number":12345678})
    assert result.goto == "booking_node"
    assert agent._explicit_slots(query) == ("12-12-2026 10:00",)


def test_supervisor_redacts_patient_id():
    llm = FakeStructuredLLM("faq")
    agent.DoctorAppointmentAgent(llm).supervisor_node({"id_number":12345678,"messages":[HumanMessage(content="My ID is 12345678. What are your opening hours?")]})
    assert "12345678" not in str(llm.requests)
    assert "REDACTED_ID" in str(llm.requests)


def test_prepare_rejects_wrong_operation_or_inferred_slot(monkeypatch,tmp_path):
    monkeypatch.setenv("PENDING_ACTION_DB_PATH",str(tmp_path/"pending.sqlite3"))
    prepare = build_prepare_tool("test", "book", ("12-12-2026 10:00",))
    for operation, date in [("cancel","12-12-2026 10:00"),("book","12-12-2026 11:00")]:
        assert "No action was prepared" in prepare.invoke({"operation":operation,"doctor_name":"jane smith","appointment_date":date})
        assert get_pending_action("test") is None
    assert "NO APPOINTMENT CHANGE" in prepare.invoke({"operation":"book","doctor_name":"jane smith","appointment_date":"12-12-2026 10:00"})


def test_arabic_medical_request_escalates_without_faq_guess(monkeypatch,tmp_path):
    monkeypatch.setenv("HANDOFF_DB_PATH",str(tmp_path/"handoff.sqlite3"))
    result = agent.DoctorAppointmentAgent(object()).faq_node({"messages":[HumanMessage(content="ما الدواء المناسب لألم الأسنان؟")],"thread_ref":"test"})
    assert result.update["escalation_status"] == "pending"
    assert "لا أستطيع تشخيص" in result.update["messages"][0].content


def test_urgent_request_overrides_pending_confirmation_without_model(authorized_test_client,monkeypatch,tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    monkeypatch.setenv("PENDING_ACTION_DB_PATH",str(tmp_path/"pending.sqlite3"))
    monkeypatch.setenv("HANDOFF_DB_PATH",str(tmp_path/"handoff.sqlite3"))
    ref = make_thread_id(12345678,"urgent-session")
    create_pending_action(ref,"book",{"doctor_name":"jane smith","desired_date":"12-12-2026 10:00"})
    with authorized_test_client(main.create_app()) as client:
        response = client.post("/execute",json={"id_number":12345678,"session_id":"urgent-session","messages":"عندي صعوبة في التنفس"})
    assert response.status_code == 200
    assert "الطوارئ فورًا" in response.json()["messages"][-1]["content"]
    assert response.json()["escalation"]["status"] == "pending"
    assert get_pending_action(ref) is None


@pytest.mark.parametrize("operation,payload,tool,outcome",[
    ("cancel",{"doctor_name":"jane smith","date":"12-12-2026 10:00"},"cancel_appointment","Successfully cancelled"),
    ("reschedule",{"doctor_name":"jane smith","old_date":"12-12-2026 10:00","new_date":"13-12-2026 11:00"},"reschedule_appointment","Successfully rescheduled for the desired time"),
])
def test_arabic_confirmation_executes_exact_stored_action_once(authorized_test_client,monkeypatch,tmp_path,operation,payload,tool,outcome):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    monkeypatch.setenv("PENDING_ACTION_DB_PATH",str(tmp_path/"pending.sqlite3"))
    create_pending_action(make_thread_id(12345678,"confirm"),operation,payload)
    calls=[]
    monkeypatch.setattr(main,tool,SimpleNamespace(invoke=lambda args:calls.append(args) or outcome))
    with authorized_test_client(main.create_app()) as client:
        graph=CheckpointingGraph()
        client.app.state.graph=graph
        for i in range(2):
            response=client.post("/execute",json={"id_number":12345678,"session_id":"confirm","messages":"نعم"})
            assert response.status_code==200
            assert ("تم التأكيد والتنفيذ" if i==0 else "لا يوجد إجراء معلق") in response.json()["messages"][-1]["content"]
    assert len(calls)==1
    assert calls[0]["id_number"].id == 12345678
    assert graph.calls == []


def test_prepare_rejects_inferred_doctor(monkeypatch,tmp_path):
    monkeypatch.setenv("PENDING_ACTION_DB_PATH",str(tmp_path/"pending.sqlite3"))
    prepare=build_prepare_tool("doctor-test","book",("12-12-2026 10:00",),("jane smith",))
    assert "No action was prepared" in prepare.invoke({"operation":"book","doctor_name":"john doe","appointment_date":"12-12-2026 10:00"})
    assert get_pending_action("doctor-test") is None


def test_failed_generation_cancels_unseen_proposal(authorized_test_client,monkeypatch,tmp_path):
    monkeypatch.delenv("GEMINI_API_KEY",raising=False)
    monkeypatch.setenv("PENDING_ACTION_DB_PATH",str(tmp_path/"pending.sqlite3"))
    thread=make_thread_id(12345678,"failure")
    class FailingAfterProposal:
        def invoke(self,payload,config):
            create_pending_action(thread,"book",{"doctor_name":"jane smith","desired_date":"12-12-2026 10:00"})
            raise RuntimeError("Synthetic failure")
    with authorized_test_client(main.create_app()) as client:
        client.app.state.graph=FailingAfterProposal()
        response=client.post("/execute",json={"id_number":12345678,"session_id":"failure","messages":"Book with Dr Smith on 12-12-2026 at 10:00"})
    assert response.status_code==500
    assert get_pending_action(thread) is None
