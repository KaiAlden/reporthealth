import json
from collections.abc import AsyncIterator

import httpx

from app.config import Settings
from app.core.observability import LLMStreamStats
from app.exceptions import AppError, ConfigError

# OpenAI 兼容模型客户端：统一处理鉴权、请求体、SSE 解析和异常转换。


class LLMClient:
    def __init__(self, settings: Settings):
        self.settings = settings

    def ensure_ready(self) -> None:
        if not self.settings.llm_configured:
            raise ConfigError("模型未配置，请先填写 LLM_BASE_URL 和 LLM_MODEL")

    def _headers(self) -> dict[str, str]:
        # 本地模型可不配 API Key，云端模型则按 OpenAI 约定传 Bearer token。
        headers = {"Content-Type": "application/json"}
        api_key = self.settings.llm_api_key.strip()
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        return headers

    def _url(self) -> str:
        # 兼容用户填写或不填写末尾斜杠的 base URL。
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
        stats: LLMStreamStats | None = None,
    ) -> AsyncIterator[str]:
        # stats 由调用方传入，用于接收 finish_reason 和 token 用量；不改变正文输出。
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
                            # SSE 的每条 data 是独立 JSON，[DONE] 表示上游正常结束。
                            data = line[5:].strip()
                        else:
                            continue
                        if data == "[DONE]":
                            break
                        try:
                            chunk = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        choices = chunk.get("choices") or []
                        # 有些供应商的最后一个只含 usage 的 chunk 没有 choices。
                        choice = (
                            choices[0]
                            if choices and isinstance(choices[0], dict)
                            else {}
                        )
                        # 记录模型停止原因和 token 用量；部分兼容接口不返回 usage。
                        if stats is not None:
                            usage = chunk.get("usage")
                            if isinstance(usage, dict):
                                try:
                                    if usage.get("prompt_tokens") is not None:
                                        stats.input_tokens = int(usage["prompt_tokens"])
                                    elif usage.get("input_tokens") is not None:
                                        stats.input_tokens = int(usage["input_tokens"])
                                    if usage.get("completion_tokens") is not None:
                                        stats.output_tokens = int(usage["completion_tokens"])
                                    elif usage.get("output_tokens") is not None:
                                        stats.output_tokens = int(usage["output_tokens"])
                                except (TypeError, ValueError):
                                    # 用量字段格式异常时不影响正文转发。
                                    pass
                            finish_reason = choice.get("finish_reason")
                            if finish_reason:
                                stats.finish_reason = str(finish_reason)
                        delta_data = choice.get("delta")
                        delta = (
                            delta_data.get("content")
                            if isinstance(delta_data, dict)
                            else None
                        )
                        if delta:
                            yield delta
        except httpx.HTTPError as exc:
            # 统一转换为业务 502，避免把供应商异常细节直接暴露给调用方。
            raise AppError(502, f"调用模型失败：{exc}") from exc
