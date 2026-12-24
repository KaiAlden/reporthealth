import json
from collections.abc import AsyncIterator

import httpx

from app.config import Settings
from app.exceptions import AppError, ConfigError


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    def ensure_ready(self) -> None:
        if not self.settings.llm_configured:
            raise ConfigError("模型未配置，请先填写 LLM_BASE_URL 和 LLM_MODEL")

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        api_key = self.settings.llm_api_key.strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def _url(self) -> str:
        return self.settings.llm_base_url.rstrip("/") + "/chat/completions"

    def _payload(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> dict:
        # 所有服务入口内部都走流式协议，以便达到字数上限时及时关闭上游。
        payload = {
            "model": model or self.settings.llm_model,
            "messages": messages,
            "stream": True,
        }
        # 仅在明确传入时发送；总览不传，保持不限制输出 token。
        if max_tokens is not None:
            payload["max_tokens"] = max_tokens
        return payload

    async def stream(
        self,
        messages: list[dict[str, str]],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        self.ensure_ready()
        payload = self._payload(
            messages,
            model=model,
            max_tokens=max_tokens,
        )
        try:
            async with httpx.AsyncClient(timeout=self.settings.llm_timeout_seconds) as client:
                async with client.stream(
                    "POST",
                    self._url(),
                    headers=self._headers(),
                    json=payload,
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if not line:
                            continue
                        if line.startswith("data:"):
                            data = line[5:].strip()
                        else:
                            continue
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                            delta = chunk["choices"][0].get("delta", {}).get("content")
                        except (json.JSONDecodeError, KeyError, IndexError, TypeError):
                            continue
                        if delta:
                            yield delta
        except httpx.HTTPError as exc:
            raise AppError(502, f"调用模型失败：{exc}") from exc
