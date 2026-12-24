from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.interpret import router as interpret_router
from app.config import get_settings
from app.core.observability import configure_logging, shutdown_logging
from app.exceptions import AppError
from app.services.interpret import InterpretService
from app.services.llm import LLMClient
from app.storage.mysql_store import MySQLStore
from app.storage.redis_store import RedisStore
from app.storage.repository import ConversationRepository

# FastAPI 应用入口：负责生命周期管理、路由挂载和统一异常处理。


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 启动时初始化存储、模型服务和日志，关闭时释放资源。
    settings = get_settings()
    redis_store = RedisStore(settings)
    mysql_store = MySQLStore(settings)
    try:
        # 未配置的存储跳过连接，由仓储层在真正读写时给出明确提示。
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
    # 共享服务挂到应用状态，API 路由通过依赖注入读取。
    app.state.interpret_service = InterpretService(
        repository,
        llm_client,
        chat_max_tokens=settings.llm_chat_max_tokens,
        chat_history_messages=settings.chat_history_messages,
        chat_model=settings.llm_chat_model.strip() or None,
    )
    configure_logging()
    try:
        yield
    finally:
        # 先停止接收请求，再关闭连接和日志后台线程。
        await redis_store.close()
        await mysql_store.close()
        shutdown_logging()


app = FastAPI(title="报告解读服务", lifespan=lifespan)
# 当前供本地和前端联调使用，允许跨域；部署到公网前应缩小来源范围。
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
    # 只返回配置状态和模型信息，不暴露密钥等敏感配置。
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
    # 业务异常自带 HTTP 状态码，统一转换为 {"code","message"} 结构。
    return JSONResponse(status_code=exc.code, content={"code": exc.code, "message": exc.message})


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_: Request, exc: RequestValidationError):
    # 将 Pydantic 校验错误统一成对外约定的 400 参数错误。
    return JSONResponse(
        status_code=400,
        content={"code": 400, "message": "请求参数不完整或格式不正确", "details": exc.errors()},
    )
