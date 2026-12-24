"""结构化请求日志：只记必要元数据，并通过队列避免阻塞响应。"""

import hashlib
import json
import logging
import queue
import sys
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from logging.handlers import QueueHandler, QueueListener, TimedRotatingFileHandler
from pathlib import Path

# 独立的请求日志器名称，不和 Uvicorn 的访问日志混用。
REQUEST_LOGGER_NAME = "reporthealth.request"
# 日志目录固定在项目根目录下，不随启动时工作目录变化。
PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_LOG_DIR = PROJECT_ROOT / "log"
APP_LOG_FILE = "app.log"
ERROR_LOG_FILE = "error.log"
LOG_BACKUP_DAYS = 30

# 模块级单例监听器，保证同一进程只创建一个日志后台线程。
_listener: QueueListener | None = None


@dataclass
class LLMStreamStats:
    """从模型流式响应中收集的诊断信息；供应商未返回时保持 None。"""

    finish_reason: str | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass
class RequestTrace:
    """一次解读请求的摘要指标，不保存报告、问题或回答正文。"""

    route: str
    stream: bool
    report_id: str
    model: str | None = None
    mode: str | None = None
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    first_delta_ms: float | None = None
    output_chars: int | None = None
    hit_char_limit: bool = False
    stats: LLMStreamStats = field(default_factory=LLMStreamStats)
    _started_at: float = field(default_factory=time.perf_counter, repr=False)
    _success: bool = field(default=False, repr=False)
    _error: BaseException | None = field(default=None, repr=False)
    _emitted: bool = field(default=False, repr=False)

    def record_first_delta(self) -> None:
        """记录第一段实际输出到达服务的时间（同步调用中表示内部首段数据）。"""
        if self.first_delta_ms is None:
            self.first_delta_ms = round(
                (time.perf_counter() - self._started_at) * 1000,
                2,
            )

    def mark_success(self, answer: str | None = None) -> None:
        self._success = True
        if answer is not None:
            self.output_chars = len(answer)

    def mark_error(self, error: BaseException) -> None:
        self._error = error

    def _fields(self) -> tuple[str, dict]:
        """组装单行 JSON；报告 ID 只保留短摘要，防止日志直接关联到个人。"""
        error = self._error
        if error is not None:
            status, event = "error", "request.failed"
        elif self._success:
            status, event = "ok", "request.completed"
        else:
            status, event = "cancelled", "request.cancelled"

        fields = {
            "request_id": self.request_id,
            "route": self.route,
            "stream": self.stream,
            "report_ref": hashlib.sha256(self.report_id.encode("utf-8")).hexdigest()[:12],
            "status": status,
            "duration_ms": round((time.perf_counter() - self._started_at) * 1000, 2),
            "first_delta_ms": self.first_delta_ms,
            "model": self.model,
            "output_chars": self.output_chars,
            "hit_char_limit": self.hit_char_limit,
            "finish_reason": self.stats.finish_reason,
            "input_tokens": self.stats.input_tokens,
            "output_tokens": self.stats.output_tokens,
        }
        if self.mode is not None:
            fields["mode"] = self.mode
        if error is not None:
            fields["error_type"] = type(error).__name__
            fields["error_code"] = getattr(error, "code", None)
        return event, fields

    def emit(self) -> None:
        """每个请求只输出一条摘要日志；重复调用会被忽略。"""
        if self._emitted:
            return
        self._emitted = True
        event, fields = self._fields()
        logger = logging.getLogger(REQUEST_LOGGER_NAME)
        extra = {"fields": fields}
        error = self._error
        if error is not None:
            logger.error(
                event,
                extra=extra,
                exc_info=(type(error), error, error.__traceback__),
            )
        elif self._success:
            logger.info(event, extra=extra)
        else:
            logger.warning(event, extra=extra)


class JsonFormatter(logging.Formatter):
    """把日志记录格式化为一行 UTF-8 JSON，便于按行检索与采集。"""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.fromtimestamp(
                record.created,
                tz=timezone.utc,
            ).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        fields = getattr(record, "fields", None)
        if isinstance(fields, dict):
            payload.update(fields)
        if record.exc_info:
            payload["traceback"] = self.formatException(record.exc_info)
        return json.dumps(payload, ensure_ascii=False, separators=(",", ":"), default=str)


class RequestQueueHandler(QueueHandler):
    """保留异常信息原样入队，交给后台线程统一格式化。"""

    def prepare(self, record: logging.LogRecord) -> logging.LogRecord:
        # 标准 QueueHandler 会清空 exc_info，导致 error.log 丢失异常栈。
        return record


def configure_logging(log_dir: str | Path | None = None) -> None:
    """将请求日志经独立队列写入 app.log 和 error.log，不再输出到终端。"""
    global _listener
    if _listener is not None:
        return

    log_queue: queue.Queue[logging.LogRecord] = queue.Queue(-1)
    logger = logging.getLogger(REQUEST_LOGGER_NAME)
    logger.setLevel(logging.INFO)
    # 不向根日志传播，避免请求摘要与 Uvicorn 日志重复。
    logger.propagate = False

    formatter = JsonFormatter()
    handlers: list[logging.Handler] = []

    # 文件位于项目根目录的 log/，不依赖服务启动时的工作目录。
    target_dir = Path(log_dir) if log_dir is not None else DEFAULT_LOG_DIR
    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        app_handler = TimedRotatingFileHandler(
            target_dir / APP_LOG_FILE,
            when="midnight",
            interval=1,
            backupCount=LOG_BACKUP_DAYS,
            encoding="utf-8",
        )
        app_handler.setLevel(logging.INFO)
        app_handler.setFormatter(formatter)
        handlers.append(app_handler)

        error_handler = TimedRotatingFileHandler(
            target_dir / ERROR_LOG_FILE,
            when="midnight",
            interval=1,
            backupCount=LOG_BACKUP_DAYS,
            encoding="utf-8",
        )
        # 只有 ERROR 及以上才额外写 error.log，正常和取消请求不会污染该文件。
        error_handler.setLevel(logging.ERROR)
        error_handler.setFormatter(formatter)
        handlers.append(error_handler)
    except OSError as exc:
        # 文件日志无法初始化时不回退到终端，避免重新出现重复输出；仅保留错误提示。
        for handler in handlers:
            handler.close()
        handlers.clear()
        sys.stderr.write(f"[logging] 无法初始化文件日志：{exc}\n")

    if not handlers:
        # 无可用文件处理器时丢弃请求摘要，也不影响服务启动和正常响应。
        logger.handlers = [logging.NullHandler()]
        return

    logger.handlers = [RequestQueueHandler(log_queue)]
    _listener = QueueListener(
        log_queue,
        *handlers,
        respect_handler_level=True,
    )
    _listener.start()


def shutdown_logging() -> None:
    """停止日志后台线程，并等待队列中的日志写完。"""
    global _listener
    if _listener is None:
        return
    listener = _listener
    _listener = None
    listener.stop()
    for handler in listener.handlers:
        handler.close()
    logger = logging.getLogger(REQUEST_LOGGER_NAME)
    logger.handlers = []
