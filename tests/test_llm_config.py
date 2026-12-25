import sys
from types import SimpleNamespace

import pytest

import utils.llms as llm_module


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, 30.0),
        ("1", 5.0),
        ("30", 30.0),
        ("600", 120.0),
        ("bad", 30.0),
    ],
)
def test_gemini_request_timeout_is_bounded(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("GEMINI_REQUEST_TIMEOUT_SECONDS", raising=False)
    else:
        monkeypatch.setenv("GEMINI_REQUEST_TIMEOUT_SECONDS", value)
    assert llm_module._timeout_seconds() == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, 2),
        ("-1", 0),
        ("3", 3),
        ("99", 5),
        ("bad", 2),
    ],
)
def test_gemini_retries_are_bounded(monkeypatch, value, expected):
    if value is None:
        monkeypatch.delenv("GEMINI_MAX_RETRIES", raising=False)
    else:
        monkeypatch.setenv("GEMINI_MAX_RETRIES", value)
    assert llm_module._max_retries() == expected


def test_model_configuration_passes_bounded_settings(monkeypatch):
    calls = []

    class FakeChatGoogleGenerativeAI:
        def __init__(self, **kwargs):
            calls.append(kwargs)

    monkeypatch.setattr(llm_module, "GEMINI_API_KEY", "test-only-key")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setenv("GEMINI_CHAT_MODEL", "test-model")
    monkeypatch.setenv("GEMINI_REQUEST_TIMEOUT_SECONDS", "20")
    monkeypatch.setenv("GEMINI_MAX_RETRIES", "4")
    monkeypatch.setitem(
        sys.modules,
        "langchain_google_genai",
        SimpleNamespace(ChatGoogleGenerativeAI=FakeChatGoogleGenerativeAI),
    )

    instance = llm_module.LLMModel()
    assert instance.model_name == "test-model"
    assert calls == [{
        "model": "test-model",
        "google_api_key": "test-only-key",
        "timeout": 20.0,
        "max_retries": 4,
    }]


def test_model_uses_supported_gemini_default(monkeypatch):
    calls = []

    class FakeChatGoogleGenerativeAI:
        def __init__(self, **kwargs):
            calls.append(kwargs)

    monkeypatch.setattr(llm_module, "GEMINI_API_KEY", "test-only-key")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GEMINI_CHAT_MODEL", raising=False)
    monkeypatch.setitem(
        sys.modules,
        "langchain_google_genai",
        SimpleNamespace(ChatGoogleGenerativeAI=FakeChatGoogleGenerativeAI),
    )

    instance = llm_module.LLMModel()
    assert instance.model_name == "gemini-3.5-flash-lite"


def test_model_fails_explicitly_when_api_key_is_missing(monkeypatch):
    monkeypatch.setattr(llm_module, "GEMINI_API_KEY", "")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GEMINI_API_KEY is not configured"):
        llm_module.LLMModel()
