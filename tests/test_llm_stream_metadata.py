import json

from app.config import Settings
from app.core.observability import LLMStreamStats
from app.services.llm import LLMClient


class FakeResponse:
    def __init__(self, lines):
        self.lines = lines

    def raise_for_status(self):
        return None

    async def aiter_lines(self):
        for line in self.lines:
            yield line


class FakeStreamContext:
    def __init__(self, lines):
        self.lines = lines

    async def __aenter__(self):
        return FakeResponse(self.lines)

    async def __aexit__(self, exc_type, exc, traceback):
        return False


class FakeAsyncClient:
    lines = []
    captured_payload = None

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return False

    def stream(self, method, url, headers, json):
        FakeAsyncClient.captured_payload = json
        return FakeStreamContext(self.lines)


async def test_stream_collects_finish_reason_and_usage(monkeypatch):
    chunks = [
        {"choices": [{"delta": {"content": "你"}, "finish_reason": None}]},
        {"choices": [{"delta": {"content": "好"}, "finish_reason": None}]},
        {"choices": [{"delta": {}, "finish_reason": "stop"}]},
        {"choices": [], "usage": {"prompt_tokens": 11, "completion_tokens": 2}},
    ]
    lines = [f"data: {json.dumps(chunk, ensure_ascii=False)}" for chunk in chunks]
    lines.append("data: [DONE]")
    FakeAsyncClient.lines = lines
    monkeypatch.setattr("app.services.llm.httpx.AsyncClient", FakeAsyncClient)

    settings = Settings(
        llm_base_url="https://example.com/v1",
        llm_model="demo-model",
    )
    stats = LLMStreamStats()

    output = [
        delta
        async for delta in LLMClient(settings).stream(
            [{"role": "user", "content": "你好"}],
            stats=stats,
        )
    ]

    assert output == ["你", "好"]
    assert stats.finish_reason == "stop"
    assert stats.input_tokens == 11
    assert stats.output_tokens == 2
    assert FakeAsyncClient.captured_payload["stream"] is True
