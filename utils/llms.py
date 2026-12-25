import os

try:
    from dotenv import load_dotenv
except ImportError:  # Keep API health/configuration checks available in minimal test environments.
    def load_dotenv():
        return False

load_dotenv()


def _timeout_seconds() -> float:
    try:
        return max(5.0, min(float(os.getenv("GEMINI_REQUEST_TIMEOUT_SECONDS", "30")), 120.0))
    except ValueError:
        return 30.0


def _max_retries() -> int:
    try:
        return max(0, min(int(os.getenv("GEMINI_MAX_RETRIES", "2")), 5))
    except ValueError:
        return 2


GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")


class LLMModel:
    """Build the shared LangChain chat model using the configured Gemini provider."""

    def __init__(self, model_name=None):
        model_name = model_name or os.getenv("GEMINI_CHAT_MODEL", "gemini-3.5-flash-lite")
        if not model_name:
            raise ValueError("Gemini chat model is not defined.")

        api_key = os.getenv("GEMINI_API_KEY") or GEMINI_API_KEY
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        try:
            from langchain_google_genai import ChatGoogleGenerativeAI
        except ImportError as exc:
            raise RuntimeError("langchain-google-genai is not installed") from exc

        self.model_name = model_name
        self.gemini_model = ChatGoogleGenerativeAI(
            model=self.model_name,
            google_api_key=api_key,
            timeout=_timeout_seconds(),
            max_retries=_max_retries(),
        )

    def get_model(self):
        return self.gemini_model


if __name__ == "__main__":
    llm_instance = LLMModel()
    llm_model = llm_instance.get_model()
    response = llm_model.invoke("hi")
    print(response)
