from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.interpret import router as interpret_router
from app.config import get_settings
from app.exceptions import AppError
from app.services.interpret import InterpretService
from app.services.llm import LLMClient
from app.storage.mysql_store import MySQLStore
from app.storage.redis_store import RedisStore
from app.storage.repository import ConversationRepository


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    redis_store = RedisStore(settings)
    mysql_store = MySQLStore(settings)
    try:
        if settings.redis_configured:
            await redis_store.connect()
        if settings.mysql_configured:
            await mysql_store.connect()
    except Exception as exc:
        await redis_store.close()
        await mysql_store.close()
        raise RuntimeError(f"存储初始化失败：{exc}") from exc

    repository = ConversationRepository(redis_store, mysql_store)
    llm_client = LLMClient(settings)
    app.state.settings = settings
    app.state.redis_store = redis_store
    app.state.mysql_store = mysql_store
    app.state.interpret_service = InterpretService(
        repository,
        llm_client,
        chat_max_tokens=settings.llm_chat_max_tokens,
        chat_history_messages=settings.chat_history_messages,
        chat_model=settings.llm_chat_model.strip() or None,
    )
    yield
    await redis_store.close()
    await mysql_store.close()


app = FastAPI(title="报告解读服务", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(interpret_router)


@app.get("/health")
async def health(request: Request):
    settings = request.app.state.settings
    return {
        "status": "ok",
        "redisConfigured": settings.redis_configured,
        "mysqlConfigured": settings.mysql_configured,
        "llmConfigured": settings.llm_configured,
        "model": settings.llm_model,
        "llmBaseUrl": settings.llm_base_url,
    }


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError):
    return JSONResponse(status_code=exc.code, content={"code": exc.code, "message": exc.message})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=400,
        content={"code": 400, "message": "请求参数不完整或格式不正确", "details": exc.errors()},
    )
