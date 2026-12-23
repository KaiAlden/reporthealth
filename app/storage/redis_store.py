import json

from redis.asyncio import Redis

from app.config import Settings
from app.exceptions import ConfigError
from app.storage.conversation import ConversationRecord


class RedisStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.client: Redis | None = None

    def _key(self, report_id: str) -> str:
        return f"reporthealth:conversation:{report_id}"

    async def connect(self) -> None:
        if not self.settings.redis_configured:
            return
        self.client = Redis(
            host=self.settings.redis_host,
            port=self.settings.redis_port,
            password=self.settings.redis_password or None,
            db=self.settings.redis_db,
            decode_responses=True,
        )
        await self.client.ping()

    async def close(self) -> None:
        if self.client is not None:
            await self.client.aclose()
            self.client = None

    def _require_client(self) -> Redis:
        if not self.settings.redis_configured or self.client is None:
            raise ConfigError("Redis 未配置或未连接，请先填写 REDIS_HOST 等配置")
        return self.client

    async def get(self, report_id: str) -> ConversationRecord | None:
        client = self._require_client()
        raw = await client.get(self._key(report_id))
        if not raw:
            return None
        return ConversationRecord.model_validate(json.loads(raw))

    async def set(self, record: ConversationRecord) -> None:
        client = self._require_client()
        await client.set(
            self._key(record.reportId),
            json.dumps(record.to_cache_dict(), ensure_ascii=False),
            ex=self.settings.redis_ttl_seconds,
        )
