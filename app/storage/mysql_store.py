from sqlalchemy import select
from sqlalchemy.dialects.mysql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import Settings
from app.exceptions import ConfigError
from app.schemas import MessageItem, ReportPayload
from app.storage.conversation import ConversationRecord
from app.storage.models import Base, ReportConversation, ReportMessage


class MySQLStore:
    def __init__(self, settings: Settings):
        self.settings = settings
        self.engine = None
        self.session_factory: async_sessionmaker[AsyncSession] | None = None

    async def connect(self) -> None:
        # 启动时创建异步引擎并按 ORM 定义补建缺失的表。
        if not self.settings.mysql_configured:
            return
        self.engine = create_async_engine(
            self.settings.mysql_dsn,
            pool_pre_ping=True,
            pool_recycle=3600,
        )
        self.session_factory = async_sessionmaker(self.engine, expire_on_commit=False)
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def close(self) -> None:
        if self.engine is not None:
            await self.engine.dispose()
            self.engine = None
            self.session_factory = None

    def _require_session_factory(self) -> async_sessionmaker[AsyncSession]:
        if not self.settings.mysql_configured or self.session_factory is None:
            raise ConfigError("MySQL 未配置或未连接，请先填写 MYSQL_HOST、MYSQL_USER、MYSQL_DATABASE 等配置")
        return self.session_factory

    async def get(self, report_id: str) -> ConversationRecord | None:
        # 主表取报告快照，消息表按自增顺序展开为统一会话模型。
        session_factory = self._require_session_factory()
        async with session_factory() as session:
            conversation = await session.scalar(
                select(ReportConversation).where(ReportConversation.report_id == report_id)
            )
            if conversation is None:
                return None
            rows = (
                await session.scalars(
                    select(ReportMessage)
                    .where(ReportMessage.report_id == report_id)
                    .order_by(ReportMessage.id.asc())
                )
            ).all()
            return ConversationRecord(
                reportId=report_id,
                report=ReportPayload.model_validate(conversation.report_json),
                messages=[MessageItem(role=row.role, content=row.content) for row in rows],
            )

    async def save(self, record: ConversationRecord) -> None:
        # 报告用幂等 upsert 更新，消息只追加快照之后新增的部分。
        session_factory = self._require_session_factory()
        async with session_factory() as session:
            stmt = insert(ReportConversation).values(
                report_id=record.reportId,
                report_json=record.report.model_dump(),
            )
            stmt = stmt.on_duplicate_key_update(
                report_json=stmt.inserted.report_json,
            )
            await session.execute(stmt)

            existing_count = len(
                (
                    await session.scalars(
                        select(ReportMessage.id).where(ReportMessage.report_id == record.reportId)
                    )
                ).all()
            )
            # 依赖“历史只追加、不修改不删除”的约定，切片取新增消息避免重复插入。
            new_messages = record.messages[existing_count:]
            for item in new_messages:
                session.add(
                    ReportMessage(
                        report_id=record.reportId,
                        role=item.role,
                        content=item.content,
                    )
                )
            await session.commit()
