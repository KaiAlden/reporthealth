from typing import Any

from pydantic import BaseModel

from app.schemas import MessageItem, ReportPayload


class ConversationRecord(BaseModel):
    # 会话的统一读写模型：报告快照和按时间顺序排列的完整消息。
    reportId: str
    report: ReportPayload
    messages: list[MessageItem]

    def to_cache_dict(self) -> dict[str, Any]:
        # Redis 需要纯 JSON 结构，这里显式把 Pydantic 子模型转成字典。
        return {
            "reportId": self.reportId,
            "report": self.report.model_dump(),
            "messages": [item.model_dump() for item in self.messages],
        }
