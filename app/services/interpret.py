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
from app.core.observability import RequestTrace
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

# 解读服务：负责会话读取、提示词组装、模型流控制、落库以及请求指标上报。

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
        # 日志中记录真正生效的模型名：测试里的 FakeLLM 没有 settings 时降级为 None。
        settings = getattr(llm_client, "settings", None)
        self.default_model = getattr(settings, "llm_model", None)

    def _new_trace(
        self,
        route: str,
        report_id: str,
        stream: bool,
        *,
        chat: bool = False,
    ) -> RequestTrace:
        # 追问允许使用独立快模型；总览始终使用默认模型。
        model = (self.chat_model or self.default_model) if chat else self.default_model
        return RequestTrace(
            route=route,
            stream=stream,
            report_id=report_id,
            model=model,
        )

    async def overview(self, request: OverviewRequest) -> OverviewResponse:
        # 先查已有会话：重复打开同一报告只回放历史，不重新消耗模型调用。
        trace = self._new_trace("overview", request.reportId, stream=False)
        try:
            existing = await self.repository.get(request.reportId)
            if existing is not None:
                trace.mode = "history"
                trace.mark_success("")
                return OverviewResponse(
                    reportId=request.reportId,
                    mode="history",
                    answer="",
                    messages=existing.messages,
                )

            # 请求已通过 schema 校验，这里转换出仅含报告字段的模型对象。
            report = ReportPayload.model_validate(request.model_dump())
            chunks: list[str] = []
            async for delta in self._stream_overview_text(
                build_overview_messages(report),
                trace=trace,
            ):
                trace.record_first_delta()
                chunks.append(delta)
            answer = "".join(chunks).strip()
            if not answer:
                raise AppError(502, "模型返回空内容")
            messages = [MessageItem(role="assistant", content=answer)]
            await self.repository.save(report, messages)
            trace.mode = "overview"
            trace.mark_success(answer)
            return OverviewResponse(
                reportId=request.reportId,
                mode="overview",
                answer=answer,
                messages=messages,
            )
        except Exception as exc:
            trace.mark_error(exc)
            raise
        finally:
            trace.emit()

    async def overview_stream(self, request: OverviewRequest) -> AsyncIterator[str]:
        trace = self._new_trace("overview", request.reportId, stream=True)
        try:
            existing = await self.repository.get(request.reportId)
            if existing is not None:
                trace.mode = "history"
                trace.mark_success("")
                payload = OverviewResponse(
                    reportId=request.reportId,
                    mode="history",
                    answer="",
                    messages=existing.messages,
                )
                yield _sse(
                    {
                        "reportId": request.reportId,
                        "done": True,
                        "mode": "history",
                        **payload.model_dump(),
                    }
                )
                return

            report = ReportPayload.model_validate(request.model_dump())
            chunks: list[str] = []
            async for delta in self._stream_overview_text(
                build_overview_messages(report),
                trace=trace,
            ):
                trace.record_first_delta()
                chunks.append(delta)
                yield _sse({"reportId": request.reportId, "delta": delta})

            answer = "".join(chunks).strip()
            if not answer:
                raise AppError(502, "模型返回空内容")
            messages = [MessageItem(role="assistant", content=answer)]
            await self.repository.save(report, messages)
            trace.mode = "overview"
            trace.mark_success(answer)
            yield _sse(
                {
                    "reportId": request.reportId,
                    "done": True,
                    "mode": "overview",
                    "answer": answer,
                    "messages": [item.model_dump() for item in messages],
                }
            )
        except Exception as exc:
            trace.mark_error(exc)
            raise
        finally:
            trace.emit()

    async def _stream_overview_text(
        self,
        messages: list[dict[str, str]],
        *,
        trace: RequestTrace,
    ) -> AsyncIterator[str]:
        """总览按完整句子输出；超过 800 字符时优先停在最后一个完整句子。"""
        # 把本次请求的统计对象传给模型客户端，用于回填停止原因和 token 用量。
        upstream = self.llm_client.stream(messages, stats=trace.stats)
        pending = ""
        emitted_chars = 0
        try:
            async for delta in upstream:
                pending += delta
                # 只切出发送已经结束的句子，未结束的半句继续留在缓冲区。
                while True:
                    sentence_end = next_sentence_end(pending)
                    if sentence_end < 0:
                        break
                    sentence = pending[:sentence_end]
                    pending = pending[sentence_end:]
                    remaining = MAX_OVERVIEW_ANSWER_CHARS - emitted_chars
                    if len(sentence) > remaining:
                        trace.hit_char_limit = True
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
                        trace.hit_char_limit = True
                        await upstream.aclose()
                        return

                remaining = MAX_OVERVIEW_ANSWER_CHARS - emitted_chars
                if len(pending) > remaining:
                    # 一句尚未结束就必然越界；不再读取上游，也不发送这句的残片。
                    trace.hit_char_limit = True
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
                else:
                    trace.hit_char_limit = True
                    if emitted_chars == 0 and remaining > 0:
                        piece = fit_overview_text(pending, remaining)
                        if piece:
                            yield piece
        finally:
            await upstream.aclose()

    async def chat(self, request: ChatRequest) -> ChatResponse:
        # 追问必须建立在已经保存的报告会话上。
        trace = self._new_trace("chat", request.reportId, stream=False, chat=True)
        try:
            existing = await self.repository.get(request.reportId)
            if existing is None:
                raise NotFoundError("当前报告还没有对话，请先调用总览接口")

            messages = build_chat_messages(
                existing.report,
                existing.messages,
                request.question,
                max_history_messages=self.chat_history_messages,
            )
            # 非流式接口同样消费模型流，以复用字符上限和截断统计逻辑。
            chunks: list[str] = []
            async for delta in self._stream_chat_answer(messages, trace=trace):
                trace.record_first_delta()
                chunks.append(delta)
            answer = "".join(chunks).strip()
            if not answer:
                raise AppError(502, "模型返回空内容")
            messages = [
                *existing.messages,
                MessageItem(role="user", content=request.question),
                MessageItem(role="assistant", content=answer),
            ]
            await self.repository.save(existing.report, messages)
            trace.mark_success(answer)
            return ChatResponse(reportId=request.reportId, answer=answer, messages=messages)
        except Exception as exc:
            trace.mark_error(exc)
            raise
        finally:
            trace.emit()

    async def chat_stream(self, request: ChatRequest) -> AsyncIterator[str]:
        # 流式追问每拿到一段就立刻发送 delta，最后统一发送 done 事件。
        trace = self._new_trace("chat", request.reportId, stream=True, chat=True)
        try:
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
            async for delta in self._stream_chat_answer(messages, trace=trace):
                trace.record_first_delta()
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
            trace.mark_success(answer)
            yield _sse(
                {
                    "reportId": request.reportId,
                    "done": True,
                    "answer": answer,
                    "messages": [item.model_dump() for item in messages],
                }
            )
        except Exception as exc:
            trace.mark_error(exc)
            raise
        finally:
            trace.emit()

    async def _stream_chat_answer(
        self,
        messages: list[dict[str, str]],
        *,
        trace: RequestTrace,
    ) -> AsyncIterator[str]:
        """流式转发追问正文，并在达到字符上限时立即停止上游生成。"""
        # 追问可覆盖模型和输出 token 上限；RequestTrace 会接收最终统计信息。
        upstream = self.llm_client.stream(
            messages,
            model=self.chat_model,
            max_tokens=self.chat_max_tokens,
            stats=trace.stats,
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
                    trace.hit_char_limit = True
                    break
        finally:
            await upstream.aclose()


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
