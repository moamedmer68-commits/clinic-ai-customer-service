import json
import math
import sys
from pathlib import Path
from types import SimpleNamespace

import agent as agent_module
from agent import DoctorAppointmentAgent
from knowledge_base import (
    FAQMatch,
    build_semantic_index,
    evaluate_retrieval,
    load_faq,
    load_or_build_faq_index,
    retrieve_faq,
    retrieve_semantic_faq,
    validate_faq_source,
)


class FakeEmbeddings:
    """Deterministic test-only embeddings with semantic topic buckets."""

    topics = {
        "open": 0,
        "opening": 0,
        "hours": 0,
        "schedule": 0,
        "visit": 0,
        "insurance": 1,
        "coverage": 1,
        "plans": 1,
        "cancel": 2,
        "cancellation": 2,
        "appointment": 2,
    }

    def __init__(self):
        self.document_calls = 0
        self.query_calls = 0

    @staticmethod
    def _embed(text):
        vector = [0.0, 0.0, 0.0, 0.0]
        for token in text.casefold().split():
            token = token.strip(".,?!")
            if token in FakeEmbeddings.topics:
                vector[FakeEmbeddings.topics[token]] += 1.0
        if not any(vector):
            vector[3] = 1.0
        norm = math.sqrt(sum(value * value for value in vector))
        return [value / norm for value in vector]

    def embed_documents(self, texts):
        self.document_calls += 1
        return [self._embed(text) for text in texts]

    def embed_query(self, text):
        self.query_calls += 1
        return self._embed(text)


def test_retrieves_supported_faq_with_keywords():
    entries = [{"id": "hours", "question": "Clinic opening hours", "keywords": ["open", "schedule"], "answer": "Approved hours."}]
    match = retrieve_faq("When are you open?", entries)
    assert match is not None
    assert match.answer == "Approved hours."
    assert match.source_id == "hours"


def test_rejects_low_evidence_and_empty_queries():
    entries = [{"question": "Clinic opening hours", "keywords": ["schedule"], "answer": "Hours."}]
    assert retrieve_faq("insurance policy", entries) is None
    assert retrieve_faq("???", entries) is None
    assert retrieve_faq("what is the and are", entries) is None


def test_strict_faq_preflight_accepts_valid_entries_and_normalizes_metadata(tmp_path):
    path = tmp_path / "approved-faq.json"
    path.write_text(json.dumps([
        {
            "id": "hours",
            "question": " Clinic hours? ",
            "answer": " Approved answer. ",
            "keywords": [" open ", ""],
            "source": {"title": "Reviewed source", "owner": "Clinic content owner"},
        }
    ]), encoding="utf-8")

    assert validate_faq_source(path) == [{
        "id": "hours",
        "question": "Clinic hours?",
        "answer": "Approved answer.",
        "keywords": ["open"],
        "source": {"title": "Reviewed source", "owner": "Clinic content owner"},
    }]


def test_strict_faq_preflight_rejects_empty_missing_malformed_and_partial_sources(tmp_path):
    import pytest

    empty = tmp_path / "empty.json"
    empty.write_text("[]", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        validate_faq_source(empty)

    missing = tmp_path / "missing.json"
    with pytest.raises(ValueError, match="cannot be read"):
        validate_faq_source(missing)

    malformed = tmp_path / "malformed.json"
    malformed.write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError, match="valid JSON"):
        validate_faq_source(malformed)

    not_a_list = tmp_path / "object.json"
    not_a_list.write_text('{"question":"Q","answer":"A"}', encoding="utf-8")
    with pytest.raises(ValueError, match="JSON list"):
        validate_faq_source(not_a_list)

    partial = tmp_path / "partial.json"
    partial.write_text(json.dumps([
        {"question": "Valid?", "answer": "Yes."},
        {"question": "Missing answer?"},
    ]), encoding="utf-8")
    with pytest.raises(ValueError, match="1 invalid record"):
        validate_faq_source(partial)


def test_faq_ingestion_rejects_empty_source_without_creating_index(tmp_path):
    import pytest

    source = tmp_path / "empty.json"
    source.write_text("[]", encoding="utf-8")
    index_dir = tmp_path / "index"

    with pytest.raises(ValueError, match="empty"):
        from knowledge_base import ingest_faq
        ingest_faq(source, index_dir, embedding_model=FakeEmbeddings())

    assert not index_dir.exists()


def test_loader_fails_closed_filters_invalid_records_and_normalizes_metadata(tmp_path):
    path = tmp_path / "faq.json"
    path.write_text(json.dumps([
        {
            "id": 42,
            "question": " Q ",
            "answer": " A ",
            "keywords": [" alpha ", "", 3],
            "source": {"title": " Approved guide ", "ignored": "value"},
        },
        {"question": "bad"},
        {"question": " ", "answer": "A"},
        4,
    ]), encoding="utf-8")
    assert load_faq(path) == [{
        "id": "42",
        "question": "Q",
        "answer": "A",
        "keywords": ["alpha"],
        "source": {"title": "Approved guide"},
    }]
    assert load_faq(tmp_path / "missing.json") == []


def test_semantic_retrieval_handles_paraphrase_and_source_metadata():
    entries = [
        {
            "id": "clinic-hours",
            "question": "What are the clinic opening hours?",
            "keywords": ["open", "schedule"],
            "answer": "Approved hours.",
            "source": {"title": "Synthetic FAQ"},
        },
        {
            "id": "insurance",
            "question": "Which insurance plans are accepted?",
            "keywords": ["insurance", "coverage"],
            "answer": "Approved insurance.",
        },
    ]
    embeddings = FakeEmbeddings()
    index = build_semantic_index(entries, embedding_model=embeddings, model_name="fake-v1")
    match = retrieve_semantic_faq(
        "When can I visit the clinic?",
        index=index,
        embedding_model=embeddings,
        min_score=0.70,
    )
    assert match is not None
    assert match.source_id == "clinic-hours"
    assert match.source == {"title": "Synthetic FAQ"}


def test_semantic_retrieval_has_safe_no_answer_threshold_and_source_filter():
    entries = [
        {"id": "hours", "question": "Clinic opening hours", "keywords": ["open"], "answer": "Hours."},
        {"id": "insurance", "question": "Accepted insurance plans", "keywords": ["coverage"], "answer": "Insurance."},
    ]
    embeddings = FakeEmbeddings()
    index = build_semantic_index(entries, embedding_model=embeddings, model_name="fake-v1")
    assert retrieve_semantic_faq(
        "unrelated pediatric orthodontics",
        index=index,
        embedding_model=embeddings,
        min_score=0.90,
    ) is None
    assert retrieve_semantic_faq(
        "When is it open?",
        index=index,
        embedding_model=embeddings,
        source_ids={"insurance"},
        min_score=0.50,
    ) is None


def test_semantic_index_persists_and_rebuilds_when_content_changes(tmp_path):
    source = tmp_path / "faq.json"
    source.write_text(json.dumps([
        {"id": "hours", "question": "Clinic opening hours", "keywords": ["open"], "answer": "Hours."},
    ]), encoding="utf-8")
    index_dir = tmp_path / "index"
    first_embeddings = FakeEmbeddings()
    first = load_or_build_faq_index(source, index_dir, embedding_model=first_embeddings, model_name="fake-v1")
    assert first_embeddings.document_calls == 1
    assert (index_dir / "metadata.json").exists()
    assert (index_dir / "embeddings.npy").exists()

    second_embeddings = FakeEmbeddings()
    second = load_or_build_faq_index(source, index_dir, embedding_model=second_embeddings, model_name="fake-v1")
    assert second.content_hash == first.content_hash
    assert second_embeddings.document_calls == 0

    source.write_text(json.dumps([
        {"id": "hours", "question": "Clinic opening hours", "keywords": ["open"], "answer": "Updated hours."},
    ]), encoding="utf-8")
    third_embeddings = FakeEmbeddings()
    rebuilt = load_or_build_faq_index(source, index_dir, embedding_model=third_embeddings, model_name="fake-v1")
    assert rebuilt.content_hash != first.content_hash
    assert third_embeddings.document_calls == 1


def test_retrieval_evaluation_reports_hit_rate_mrr_and_no_answer_rate():
    entries = [
        {"id": "clinic-hours", "question": "Clinic opening hours", "keywords": ["open"], "answer": "Hours."},
        {"id": "insurance", "question": "Accepted insurance plans", "keywords": ["coverage"], "answer": "Insurance."},
        {"id": "cancellation", "question": "How to cancel an appointment", "keywords": ["cancel"], "answer": "Cancel."},
    ]
    embeddings = FakeEmbeddings()
    index = build_semantic_index(entries, embedding_model=embeddings, model_name="fake-v1")
    evaluation_cases = json.loads(
        (Path(__file__).parent / "fixtures" / "faq_retrieval_eval.json").read_text(encoding="utf-8")
    )
    metrics = evaluate_retrieval(
        evaluation_cases,
        index,
        embedding_model=embeddings,
        k=1,
        min_score=0.70,
    )
    assert metrics["hit_rate_at_k"] == 1.0
    assert metrics["mrr"] == 1.0
    assert metrics["no_answer_rate"] == 1.0


def test_faq_node_uses_grounded_semantic_match_and_unknown_fallback(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "clinic_faq.json").write_text("[]", encoding="utf-8")
    monkeypatch.setattr(agent_module, "__file__", str(tmp_path / "agent.py"))

    def fake_retrieve(query, **kwargs):
        if query == "When are you open?":
            return FAQMatch(
                answer="Verified hours.",
                question="Clinic opening hours",
                score=0.91,
                source_id="clinic-hours",
            )
        return None

    monkeypatch.setattr(agent_module, "retrieve_semantic_faq", fake_retrieve)
    monkeypatch.setenv("HANDOFF_DB_PATH", str(tmp_path / "handoffs.sqlite3"))
    service = DoctorAppointmentAgent(llm_model=object())
    answer = service.faq_node({"query": "When are you open?", "messages": []}).update["messages"][0].content
    assert answer == "Verified hours.\n\nSource: clinic-hours"

    unknown_result = service.faq_node({"query": "Insurance coverage?", "messages": []})
    unknown = unknown_result.update["messages"][0].content
    assert "I’ve escalated this request" in unknown
    assert "pending human review" in unknown
    assert unknown_result.update["escalation_status"] == "pending"


def test_faq_node_refuses_medical_advice_requests(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "clinic_faq.json").write_text("[]", encoding="utf-8")
    monkeypatch.setattr(agent_module, "__file__", str(tmp_path / "agent.py"))
    monkeypatch.setenv("HANDOFF_DB_PATH", str(tmp_path / "handoffs.sqlite3"))
    service = DoctorAppointmentAgent(llm_model=object())

    result = service.faq_node({"query": "What medicine should I take for tooth pain?", "messages": []})
    assert "can’t diagnose" in result.update["messages"][0].content
    assert "treatment" in result.update["messages"][0].content


def test_default_embedding_provider_uses_gemini_and_configured_model(monkeypatch):
    import knowledge_base as knowledge_module

    calls = []

    class FakeGoogleGenerativeAIEmbeddings:
        def __init__(self, **kwargs):
            calls.append(kwargs)

    knowledge_module.get_default_embedding_model.cache_clear()
    monkeypatch.setenv("GEMINI_API_KEY", "test-only-key")
    monkeypatch.setenv("FAQ_EMBEDDING_MODEL", "test-embedding-model")
    monkeypatch.setitem(
        sys.modules,
        "langchain_google_genai",
        SimpleNamespace(GoogleGenerativeAIEmbeddings=FakeGoogleGenerativeAIEmbeddings),
    )

    model = knowledge_module.get_default_embedding_model()
    assert isinstance(model, FakeGoogleGenerativeAIEmbeddings)
    assert calls == [{
        "model": "test-embedding-model",
        "google_api_key": "test-only-key",
    }]
    knowledge_module.get_default_embedding_model.cache_clear()


def test_default_embedding_provider_requires_gemini_key(monkeypatch):
    import pytest
    import knowledge_base as knowledge_module

    knowledge_module.get_default_embedding_model.cache_clear()
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is not configured"):
        knowledge_module.get_default_embedding_model()
    knowledge_module.get_default_embedding_model.cache_clear()


def test_gemini_embedding_defaults_use_a_separate_index_directory():
    from knowledge_base import DEFAULT_EMBEDDING_MODEL, DEFAULT_INDEX_DIR

    assert DEFAULT_EMBEDDING_MODEL == "gemini-embedding-001"
    assert DEFAULT_INDEX_DIR == "data/faq_index_gemini"


def test_model_change_rebuilds_index_and_checks_vector_dimensions(tmp_path):
    import pytest
    source = tmp_path / "faq.json"
    source.write_text(json.dumps([{"id":"hours","question":"Clinic opening hours","answer":"Synthetic answer"}]), encoding="utf-8")
    index_dir = tmp_path / "index"
    first = FakeEmbeddings()
    load_or_build_faq_index(source, index_dir, embedding_model=first, model_name="legacy-test")
    second = FakeEmbeddings()
    rebuilt = load_or_build_faq_index(source, index_dir, embedding_model=second, model_name="gemini-test")
    assert second.document_calls == 1
    assert rebuilt.model_name == "gemini-test"
    meta = json.loads((index_dir / "metadata.json").read_text(encoding="utf-8"))
    assert meta["dimension"] == 4 and meta["model_name"] == "gemini-test"

    class WrongDimension(FakeEmbeddings):
        def embed_query(self, text):
            return [1.0, 0.0]
    with pytest.raises(ValueError, match="dimension"):
        rebuilt.search("hours", embedding_model=WrongDimension())


def test_nonfinite_embeddings_are_rejected():
    import pytest

    class BadEmbeddings(FakeEmbeddings):
        def embed_documents(self, texts):
            return [[float("nan"), 1.0] for _ in texts]
    with pytest.raises(ValueError, match="non-finite"):
        build_semantic_index([{"question":"Hours", "answer":"Synthetic"}], embedding_model=BadEmbeddings())


def test_bilingual_semantic_retrieval_with_synthetic_vectors():
    # These controlled vectors test the pipeline, not Google's semantic quality.
    class BilingualEmbeddings(FakeEmbeddings):
        @staticmethod
        def _embed(text):
            lowered = text.casefold()
            if any(w in lowered for w in ("hours", "open", "\u0645\u0648\u0627\u0639\u064a\u062f", "\u0633\u0627\u0639\u0627\u062a")):
                return [1.0, 0.0, 0.0]
            if any(w in lowered for w in ("insurance", "\u062a\u0623\u0645\u064a\u0646")):
                return [0.0, 1.0, 0.0]
            return [0.0, 0.0, 1.0]

    entries = [
        {"id":"hours","question":"Clinic opening hours", "answer":"Synthetic hours"},
        {"id":"insurance","question":"Insurance plans", "answer":"Synthetic insurance"},
    ]
    index = build_semantic_index(entries, embedding_model=BilingualEmbeddings(), model_name="synthetic")
    cases = [
        {"query":"When are you open?", "expected_source_id":"hours"},
        {"query":"\u0645\u0627 \u0645\u0648\u0627\u0639\u064a\u062f \u0627\u0644\u0639\u0645\u0644\u061f", "expected_source_id":"hours"},
        {"query":"\u0647\u0644 \u064a\u0648\u062c\u062f \u062a\u0623\u0645\u064a\u0646\u061f", "expected_source_id":"insurance"},
        {"query":"Unrelated question", "expected_source_id":None},
    ]
    metrics = evaluate_retrieval(cases, index, k=1, min_score=0.9)
    assert metrics["hit_rate_at_k"] == metrics["no_answer_rate"] == 1.0
