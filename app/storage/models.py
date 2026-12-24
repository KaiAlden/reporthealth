from datetime import datetime

from sqlalchemy import BigInteger, DateTime, String, Text, func
from sqlalchemy.dialects.mysql import JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # SQLAlchemy 2.0 声明式模型基类。
    pass


class ReportConversation(Base):
    # 每份报告一行，保存报告原始结构及创建/更新时间。
    __tablename__ = "report_conversation"
    __table_args__ = {
        "comment": "报告解读对话主表：记录每份报告对应的对话及报告快照",
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
    }

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True, comment="自增主键"
    )
    report_id: Mapped[str] = mapped_column(
        String(128),
        unique=True,
        nullable=False,
        comment="前端传入的报告唯一ID，同一报告对应同一段对话",
    )
    report_json: Mapped[dict] = mapped_column(
        JSON, nullable=False, comment="当前检测报告完整JSON内容（含舌象与五型内容）"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        comment="对话首次创建时间（YYYY-MM-DD HH:MM:SS）",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
        comment="对话最近更新时间（YYYY-MM-DD HH:MM:SS）",
    )


class ReportMessage(Base):
    # 每轮消息一行，按自增 ID 排序即可还原对话顺序。
    __tablename__ = "report_message"
    __table_args__ = {
        "comment": "报告解读消息明细表：按顺序记录总览与多轮问答内容",
        "mysql_engine": "InnoDB",
        "mysql_charset": "utf8mb4",
    }

    id: Mapped[int] = mapped_column(
        BigInteger, primary_key=True, autoincrement=True, comment="自增主键，同时用于保证消息顺序"
    )
    report_id: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        index=True,
        comment="所属报告ID，关联 report_conversation.report_id",
    )
    role: Mapped[str] = mapped_column(
        String(32), nullable=False, comment="消息角色：user（用户提问）或 assistant（助手回答）"
    )
    content: Mapped[str] = mapped_column(Text, nullable=False, comment="消息正文内容")
    created_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        server_default=func.now(),
        comment="消息创建时间（YYYY-MM-DD HH:MM:SS）",
    )
