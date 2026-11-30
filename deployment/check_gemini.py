"""Opt-in live Gemini smoke test. Sends synthetic data only; never prints a key."""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv


def main():
    load_dotenv(ROOT / ".env")
    if not os.getenv("GEMINI_API_KEY", "").strip():
        print("BLOCKED: configure GEMINI_API_KEY in the local .env first")
        return 2
    try:
        import numpy as np
        from langchain_core.messages import HumanMessage, ToolMessage
        from langchain_core.tools import tool
        from agent import Router
        from knowledge_base import get_default_embedding_model, build_semantic_index
        from utils.llms import LLMModel

        @tool
        def demo_value() -> str:
            """Return a synthetic test value."""
            return "synthetic-42"

        model = LLMModel().get_model()
        route = model.with_structured_output(Router).invoke(
            "Classify a synthetic request for clinic opening hours. Return intent faq."
        )
        assert Router.model_validate(route).intent == "faq"
        print("LIVE_STRUCTURED_OUTPUT_PASS")

        bound = model.bind_tools([demo_value])
        question = HumanMessage(content="Call demo_value to obtain the test value, then report it.")
        response = bound.invoke([question])
        assert len(response.tool_calls) == 1
        call = response.tool_calls[0]
        assert call["name"] == demo_value.name
        result = demo_value.invoke(call["args"])
        answer = bound.invoke([question, response, ToolMessage(content=result, tool_call_id=call["id"])])
        assert answer.content
        print("LIVE_TOOL_CALL_ROUND_TRIP_PASS")

        embedding = get_default_embedding_model()
        docs = [
            {"id": "synthetic-hours", "question": "Example clinic opening hours", "answer": "Synthetic example"},
            {"id": "synthetic-insurance", "question": "Example insurance policy", "answer": "Synthetic example"},
        ]
        index = build_semantic_index(docs, embedding_model=embedding)
        dimension = index.embeddings.shape[1]
        assert dimension > 0 and np.isfinite(index.embeddings).all()
        query = embedding.embed_query("What are the opening hours?")
        assert len(query) == dimension and np.isfinite(query).all()
        print("LIVE_EMBEDDING_DIMENSION", dimension)
        print("LIVE_GEMINI_SMOKE_PASS")
        return 0
    except Exception as exc:
        # Provider exceptions can contain request metadata. Do not print the raw exception.
        print("LIVE_GEMINI_SMOKE_FAILED:", type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
