from typing import Any

from pydantic import BaseModel

from app.schemas import MessageItem, ReportPayload


class ConversationRecord(BaseModel):
    reportId: str
    report: ReportPayload
    messages: list[MessageItem]

    def to_cache_dict(self) -> dict[str, Any]:
        return {
            "reportId": self.reportId,
            "report": self.report.model_dump(),
            "messages": [item.model_dump() for item in self.messages],
        }
