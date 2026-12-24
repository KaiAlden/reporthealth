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


def test_llm_payload_supports_chat_model_and_output_limit():
    settings = Settings(
        llm_base_url="https://example.com/v1",
        llm_model="overview-model",
    )
    client = LLMClient(settings)

    payload = client._payload(
        [{"role": "user", "content": "你好"}],
        model="fast-chat-model",
        max_tokens=450,
    )

    assert payload["model"] == "fast-chat-model"
    assert payload["stream"] is True
    assert payload["max_tokens"] == 450
    assert settings.llm_chat_model == ""
    assert settings.llm_chat_max_tokens == 450
    assert settings.chat_history_messages == 8


def test_overview_payload_uses_default_model_and_no_token_cap():
    settings = Settings(
        llm_base_url="https://example.com/v1",
        llm_model="overview-model",
    )
    client = LLMClient(settings)

    payload = client._payload([])

    assert payload["model"] == "overview-model"
    assert payload["stream"] is True
    assert "max_tokens" not in payload
