import pytest
from fastapi.testclient import TestClient

from app.core.constants import (
    FALLBACK_REFERENCE,
    MEDICAL_SAFETY_REFERENCE,
    PRODUCT_GUIDE_REFERENCE,
)
from app.main import app
from app.schemas import MessageItem, ReportPayload
from app.services.interpret import InterpretService
from app.storage.conversation import ConversationRecord


SAMPLE_REPORT = {
    # 测试夹具统一使用一份五型齐全的报告，覆盖导型、兼夹型和轻度型。
    "reportId": "report-001",
    "tongue": "舌色淡红，苔状斑驳苔，苔质白腻苔、白苔，其它非裂纹舌、非胖大舌、齿痕、舌面不平",
    "types": [
        {
            "typeCode": 0,
            "typeName": "金型",
            "ratio": 6,
            "feature": "肺气虚，易感冒",
            "embody": "补肺益气",
            "viscera": "肺卫不固",
            "mood": "容易悲伤",
            "physique": "皮肤偏干",
            "extra": "声音低弱",
            "recommendText": "金型对应锅介绍",
        },
        {
            "typeCode": 1,
            "typeName": "木型",
            "ratio": 24,
            "feature": "肝气郁滞",
            "embody": "疏肝理气",
            "viscera": "肝失疏泄",
            "mood": "情绪起伏较大",
            "physique": "容易疲劳",
            "extra": "压力偏大时易发紧",
            "recommendText": "木型对应锅介绍",
        },
        {
            "typeCode": 2,
            "typeName": "水型",
            "ratio": 39,
            "feature": "肾精不足、肾阳偏弱、身体缺少温养。",
            "embody": "填精滋养肾气，温阳固本，注意保暖，不要过度耗损精力。",
            "viscera": "肾好比身体的先天之本。",
            "mood": "容易惶恐不安，精力不足。",
            "physique": "骨骼偏弱，容易耳鸣。",
            "extra": "容易精力透支，畏寒喜暖。",
            "recommendText": "温润固本汤，适合寒凉体质。",
        },
        {
            "typeCode": 3,
            "typeName": "火型",
            "ratio": 25,
            "feature": "心火偏旺",
            "embody": "清心降火",
            "viscera": "心神偏亢",
            "mood": "心烦急躁",
            "physique": "面色发红",
            "extra": "容易失眠",
            "recommendText": "火型对应锅介绍",
        },
        {
            "typeCode": 4,
            "typeName": "土型",
            "ratio": 6,
            "feature": "脾胃运化偏弱",
            "embody": "健脾益气",
            "viscera": "脾胃虚弱",
            "mood": "思虑较多",
            "physique": "肌肉松软",
            "extra": "饭后易困",
            "recommendText": "土型对应锅介绍",
        },
    ],
}


class FakeRepository:
    # 用内存字典模拟 Redis/MySQL 会话读写，避免测试依赖外部服务。
    def __init__(self):
        self.records: dict[str, ConversationRecord] = {}

    async def get(self, report_id: str):
        return self.records.get(report_id)

    async def save(self, report: ReportPayload, messages: list[MessageItem]):
        record = ConversationRecord(reportId=report.reportId, report=report, messages=messages)
        self.records[report.reportId] = record
        return record


class FakeLLM:
    # 可编程的假模型：默认逐字流式返回，并允许用例注入长回答或指定停止原因。
    def __init__(self):
        self.calls = 0
        self.requests = []
        self.next_chat_reply = None
        self.next_overview_reply = None
        self.last_yielded = 0
        self.next_finish_reason = "stop"
        self.next_input_tokens = None
        self.next_output_tokens = None

    def _reply_text(self, messages):
        last = messages[-1]["content"]
        if "生成总览" in last:
            if self.next_overview_reply is not None:
                text = self.next_overview_reply
                self.next_overview_reply = None
                return text
            return "这是总览"
        if self.next_chat_reply is not None:
            text = self.next_chat_reply
            self.next_chat_reply = None
            return text
        if "天气" in last:
            return FALLBACK_REFERENCE
        if "糖尿病" in last:
            return MEDICAL_SAFETY_REFERENCE
        if "还有别的吗" in last:
            return PRODUCT_GUIDE_REFERENCE
        return f"回答：{last}"

    async def stream(self, messages, **options):
        self.calls += 1
        self.requests.append({"messages": messages, "options": options})
        text = self._reply_text(messages)
        self.last_yielded = 0
        for char in text:
            self.last_yielded += 1
            yield char
        # 模拟供应商在最后一个 chunk 中返回 stop reason 和可选 usage。
        stats = options.get("stats")
        if stats is not None:
            stats.finish_reason = self.next_finish_reason
            stats.input_tokens = self.next_input_tokens
            stats.output_tokens = self.next_output_tokens


@pytest.fixture
def client():
    fake_repo = FakeRepository()
    fake_llm = FakeLLM()
    # 不进入 TestClient 的上下文，避免触发 lifespan 连接真实 Redis/MySQL。
    test_client = TestClient(app)
    test_client.app.state.interpret_service = InterpretService(fake_repo, fake_llm)
    test_client.fake_repo = fake_repo
    test_client.fake_llm = fake_llm
    yield test_client
