import json
from collections.abc import AsyncIterator

from app.core.limits import (
    DEFAULT_CHAT_HISTORY_MESSAGES,
    DEFAULT_CHAT_MAX_TOKENS,
    MAX_CHAT_ANSWER_CHARS,
    MAX_OVERVIEW_ANSWER_CHARS,
    fit_overview_text,
    next_sentence_end,
)
from app.core.prompt import build_chat_messages, build_overview_messages
from app.exceptions import AppError, NotFoundError
from app.schemas import (
    ChatRequest,
    ChatResponse,
    MessageItem,
    OverviewRequest,
    OverviewResponse,
    ReportPayload,
)
from app.services.llm import LLMClient
from app.storage.repository import ConversationRepository


class InterpretService:
    def __init__(
        self,
        repository: ConversationRepository,
        llm_client: LLMClient,
        *,
        chat_max_tokens: int = DEFAULT_CHAT_MAX_TOKENS,
        chat_history_messages: int = DEFAULT_CHAT_HISTORY_MESSAGES,
        chat_model: str | None = None,
    ):
        self.repository = repository
        self.llm_client = llm_client
        self.chat_max_tokens = chat_max_tokens
        self.chat_history_messages = chat_history_messages
        self.chat_model = chat_model.strip() if chat_model else None

    async def overview(self, request: OverviewRequest) -> OverviewResponse:
        existing = await self.repository.get(request.reportId)
        if existing is not None:
            return OverviewResponse(
                reportId=request.reportId,
                mode="history",
                answer="",
                messages=existing.messages,
            )

        report = ReportPayload.model_validate(request.model_dump())
        chunks = [
            delta
            async for delta in self._stream_overview_text(
                build_overview_messages(report)
            )
        ]
        answer = "".join(chunks).strip()
        if not answer:
            raise AppError(502, "模型返回空内容")
        messages = [MessageItem(role="assistant", content=answer)]
        await self.repository.save(report, messages)
        return OverviewResponse(
            reportId=request.reportId,
            mode="overview",
            answer=answer,
            messages=messages,
        )

    async def overview_stream(self, request: OverviewRequest) -> AsyncIterator[str]:
        existing = await self.repository.get(request.reportId)
        if existing is not None:
            payload = OverviewResponse(
                reportId=request.reportId,
                mode="history",
                answer="",
                messages=existing.messages,
            )
            yield _sse({"reportId": request.reportId, "done": True, "mode": "history", **payload.model_dump()})
            return

        report = ReportPayload.model_validate(request.model_dump())
        chunks: list[str] = []
        async for delta in self._stream_overview_text(
            build_overview_messages(report)
        ):
            chunks.append(delta)
            yield _sse({"reportId": request.reportId, "delta": delta})

        answer = "".join(chunks).strip()
        if not answer:
            raise AppError(502, "模型返回空内容")
        messages = [MessageItem(role="assistant", content=answer)]
        await self.repository.save(report, messages)
        yield _sse(
            {
                "reportId": request.reportId,
                "done": True,
                "mode": "overview",
                "answer": answer,
                "messages": [item.model_dump() for item in messages],
            }
        )

    async def _stream_overview_text(
        self,
        messages: list[dict[str, str]],
    ) -> AsyncIterator[str]:
        """总览按完整句子输出；超过 800 字符时优先停在最后一个完整句子。"""
        upstream = self.llm_client.stream(messages)
        pending = ""
        emitted_chars = 0
        try:
            async for delta in upstream:
                pending += delta
                while True:
                    sentence_end = next_sentence_end(pending)
                    if sentence_end < 0:
                        break
                    sentence = pending[:sentence_end]
                    pending = pending[sentence_end:]
                    remaining = MAX_OVERVIEW_ANSWER_CHARS - emitted_chars
                    if len(sentence) > remaining:
                        if emitted_chars == 0 and remaining > 0:
                            piece = fit_overview_text(sentence, remaining)
                            if piece:
                                emitted_chars += len(piece)
                                yield piece
                        await upstream.aclose()
                        return
                    emitted_chars += len(sentence)
                    yield sentence
                    if emitted_chars >= MAX_OVERVIEW_ANSWER_CHARS:
                        await upstream.aclose()
                        return

                remaining = MAX_OVERVIEW_ANSWER_CHARS - emitted_chars
                if len(pending) > remaining:
                    # 一句尚未结束就必然越界；不再读取上游，也不发送这句的残片。
                    if emitted_chars == 0 and remaining > 0:
                        piece = fit_overview_text(pending, remaining)
                        if piece:
                            emitted_chars += len(piece)
                            yield piece
                    await upstream.aclose()
                    return

            if pending:
                remaining = MAX_OVERVIEW_ANSWER_CHARS - emitted_chars
                if len(pending) <= remaining:
                    yield pending
                elif emitted_chars == 0 and remaining > 0:
                    piece = fit_overview_text(pending, remaining)
                    if piece:
                        yield piece
        finally:
            await upstream.aclose()

    async def chat(self, request: ChatRequest) -> ChatResponse:
        existing = await self.repository.get(request.reportId)
        if existing is None:
            raise NotFoundError("当前报告还没有对话，请先调用总览接口")

        messages = build_chat_messages(
            existing.report,
            existing.messages,
            request.question,
            max_history_messages=self.chat_history_messages,
        )
        chunks = [delta async for delta in self._stream_chat_answer(messages)]
        answer = "".join(chunks).strip()
        if not answer:
            raise AppError(502, "模型返回空内容")
        messages = [
            *existing.messages,
            MessageItem(role="user", content=request.question),
            MessageItem(role="assistant", content=answer),
        ]
        await self.repository.save(existing.report, messages)
        return ChatResponse(reportId=request.reportId, answer=answer, messages=messages)

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[str]:
        existing = await self.repository.get(request.reportId)
        if existing is None:
            raise NotFoundError("当前报告还没有对话，请先调用总览接口")

        messages = build_chat_messages(
            existing.report,
            existing.messages,
            request.question,
            max_history_messages=self.chat_history_messages,
        )
        chunks: list[str] = []
        async for delta in self._stream_chat_answer(messages):
            chunks.append(delta)
            yield _sse({"reportId": request.reportId, "delta": delta})

        answer = "".join(chunks).strip()
        if not answer:
            raise AppError(502, "模型返回空内容")
        messages = [
            *existing.messages,
            MessageItem(role="user", content=request.question),
            MessageItem(role="assistant", content=answer),
        ]
        await self.repository.save(existing.report, messages)
        yield _sse(
            {
                "reportId": request.reportId,
                "done": True,
                "answer": answer,
                "messages": [item.model_dump() for item in messages],
            }
        )

    async def _stream_chat_answer(
        self,
        messages: list[dict[str, str]],
    ) -> AsyncIterator[str]:
        """流式转发追问正文，并在达到 200 字符时立即停止上游生成。"""
        upstream = self.llm_client.stream(
            messages,
            model=self.chat_model,
            max_tokens=self.chat_max_tokens,
        )
        emitted_chars = 0
        try:
            async for delta in upstream:
                remaining = MAX_CHAT_ANSWER_CHARS - emitted_chars
                if remaining <= 0:
                    break
                # 按字符截取，保证多字节中文不会被拆成半个字。
                piece = delta[:remaining]
                if piece:
                    emitted_chars += len(piece)
                    yield piece
                if emitted_chars >= MAX_CHAT_ANSWER_CHARS:
                    break
        finally:
            await upstream.aclose()


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
