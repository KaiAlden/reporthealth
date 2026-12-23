import json
from collections.abc import AsyncIterator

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
    def __init__(self, repository: ConversationRepository, llm_client: LLMClient):
        self.repository = repository
        self.llm_client = llm_client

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
        answer = await self.llm_client.complete(build_overview_messages(report))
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
        async for delta in self.llm_client.stream(build_overview_messages(report)):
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

    async def chat(self, request: ChatRequest) -> ChatResponse:
        existing = await self.repository.get(request.reportId)
        if existing is None:
            raise NotFoundError("当前报告还没有对话，请先调用总览接口")

        answer = await self.llm_client.complete(
            build_chat_messages(existing.report, existing.messages, request.question)
        )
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

        chunks: list[str] = []
        async for delta in self.llm_client.stream(
            build_chat_messages(existing.report, existing.messages, request.question)
        ):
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


def _sse(payload: dict) -> str:
    return f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
