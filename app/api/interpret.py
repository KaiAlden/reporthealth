from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.schemas import ChatRequest, ChatResponse, OverviewRequest, OverviewResponse
from app.services.interpret import InterpretService

# 解读接口前缀；路由只处理 HTTP 协议，业务编排在 InterpretService。
router = APIRouter(prefix="/api/report-interpret", tags=["report-interpret"])


def get_interpret_service(request: Request) -> InterpretService:
    # 复用应用启动时创建的单例服务，避免每个请求重新连接存储或模型。
    return request.app.state.interpret_service


@router.post("/overview", response_model=OverviewResponse)
async def create_overview(
    payload: OverviewRequest,
    service: InterpretService = Depends(get_interpret_service),
):
    # 流式返回 SSE，非流式等待完整结果后返回普通 JSON。
    if payload.stream:
        return StreamingResponse(
            service.overview_stream(payload),
            media_type="text/event-stream",
        )
    return await service.overview(payload)


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    service: InterpretService = Depends(get_interpret_service),
):
    if payload.stream:
        return StreamingResponse(
            service.chat_stream(payload),
            media_type="text/event-stream",
        )
    return await service.chat(payload)
