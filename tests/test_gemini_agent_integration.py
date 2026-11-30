"""Exercise the real Gemini adapter and LangGraph tool loop without a network request."""
import json
import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult
from langchain_google_genai import ChatGoogleGenerativeAI
from agent import DoctorAppointmentAgent
from support.pending_actions import get_pending_action
from utils.llms import LLMModel


@pytest.mark.parametrize("intent", ["availability", "book"])
def test_gemini_adapter_structured_routing_and_tool_loop(monkeypatch, tmp_path, intent):
    monkeypatch.setenv("GEMINI_API_KEY", "synthetic-test-only")
    monkeypatch.setenv("PENDING_ACTION_DB_PATH", str(tmp_path / "pending.sqlite3"))
    csv = tmp_path / "appointments.csv"
    csv.write_text("date_slot,specialization,doctor_name,is_available,patient_to_attend\n"
                   "12-12-2026 10:00,general_dentist,jane smith,True,\n", encoding="utf-8")
    monkeypatch.setenv("APPOINTMENT_CSV_PATH", str(csv))
    original = csv.read_bytes()
    calls = []

    def generate(self, messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            # Current Gemini adapter uses native JSON-schema structured output.
            message = AIMessage(content=json.dumps({"intent": intent, "reasoning": "Synthetic route"}))
        elif len(calls) == 2:
            name = "check_availability_by_doctor" if intent == "availability" else "prepare_appointment_change"
            args = ({"desired_date": {"date": "12-12-2026"}, "doctor_name": "jane smith"}
                    if intent == "availability" else
                    {"operation": "book", "doctor_name": "jane smith", "appointment_date": "12-12-2026 10:00"})
            message = AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": "tool-1"}])
        else:
            assert isinstance(messages[-1], ToolMessage)
            output = str(messages[-1].content)
            assert ("Available slots" if intent == "availability" else "NO APPOINTMENT CHANGE") in output
            message = AIMessage(content="Synthetic tool result; no mutation.")
        return ChatResult(generations=[ChatGeneration(message=message)])

    monkeypatch.setattr(ChatGoogleGenerativeAI, "_generate", generate)
    graph = DoctorAppointmentAgent(llm_model=LLMModel().get_model()).workflow()
    query = ("Is Dr Smith available on 12-12-2026 at 10:00?" if intent == "availability"
             else "Book with Dr Smith on 12-12-2026 at 10:00")
    result = graph.invoke({"messages": [HumanMessage(content=query)],
                           "id_number": 12345678, "thread_ref": "synthetic-thread"})
    assert len(calls) == 3
    assert result["messages"][-1].name == ("information_node" if intent == "availability" else "booking_node")
    assert csv.read_bytes() == original
    pending = get_pending_action("synthetic-thread")
    assert (pending is not None) == (intent == "book")
