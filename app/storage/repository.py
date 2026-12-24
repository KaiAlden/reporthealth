from app.exceptions import ConfigError
from app.schemas import MessageItem, ReportPayload
from app.storage.conversation import ConversationRecord
from app.storage.mysql_store import MySQLStore
from app.storage.redis_store import RedisStore


class ConversationRepository:
    # 存储协调层：Redis 负责加速读取，MySQL 负责持久化真值。
    def __init__(self, redis_store: RedisStore, mysql_store: MySQLStore):
        self.redis_store = redis_store
        self.mysql_store = mysql_store

    def ensure_ready(self) -> None:
        # 两个存储都是业务依赖，缺少任意一个都直接报配置错误。
        if not self.redis_store.settings.redis_configured:
            raise ConfigError("Redis 未配置，请先填写 REDIS_HOST 等配置")
        if not self.mysql_store.settings.mysql_configured:
            raise ConfigError("MySQL 未配置，请先填写 MYSQL_HOST、MYSQL_USER、MYSQL_DATABASE 等配置")

    async def get(self, report_id: str) -> ConversationRecord | None:
        # cache-aside：先读缓存，未命中再查 MySQL 并回填。
        self.ensure_ready()
        cached = await self.redis_store.get(report_id)
        if cached is not None:
            return cached
        stored = await self.mysql_store.get(report_id)
        if stored is not None:
            await self.redis_store.set(stored)
        return stored

    async def save(
        self,
        report: ReportPayload,
        messages: list[MessageItem],
    ) -> ConversationRecord:
        # 先落 MySQL 再更新 Redis，保证缓存可由持久化数据重建。
        self.ensure_ready()
        record = ConversationRecord(
            reportId=report.reportId,
            report=report,
            messages=messages,
        )
        await self.mysql_store.save(record)
        await self.redis_store.set(record)
        return record
