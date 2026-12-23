from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.schemas import ChatRequest, ChatResponse, OverviewRequest, OverviewResponse
from app.services.interpret import InterpretService

router = APIRouter(prefix="/api/report-interpret", tags=["report-interpret"])


def get_interpret_service(request: Request) -> InterpretService:
    return request.app.state.interpret_service


@router.post("/overview", response_model=OverviewResponse)
async def create_overview(
    payload: OverviewRequest,
    service: InterpretService = Depends(get_interpret_service),
):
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
