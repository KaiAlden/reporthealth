from app.config import Settings
from app.services.llm import LLMClient


def test_llm_ready_without_api_key_for_local_model():
    settings = Settings(
        llm_base_url="http://127.0.0.1:11434/v1",
        llm_api_key="",
        llm_model="qwen2.5",
    )
    assert settings.llm_configured is True
    client = LLMClient(settings)
    assert "Authorization" not in client._headers()
    assert client._url() == "http://127.0.0.1:11434/v1/chat/completions"


def test_llm_requires_base_url_and_model():
    settings = Settings(llm_base_url="", llm_api_key="sk-xxx", llm_model="")
    assert settings.llm_configured is False


def test_cloud_model_sends_api_key_header():
    settings = Settings(
        llm_base_url="https://example.com/v1",
        llm_api_key="sk-xxx",
        llm_model="demo-model",
    )
    client = LLMClient(settings)
    assert client._headers()["Authorization"] == "Bearer sk-xxx"
