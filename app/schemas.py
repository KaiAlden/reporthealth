from typing import Literal

from pydantic import BaseModel, Field, field_validator


# 类型代码与默认名称的映射；未知代码统一按土型处理。
TYPE_CODE_NAME = {
    0: "金型",
    1: "木型",
    2: "水型",
    3: "火型",
}


def resolve_type_name(type_code: int, type_name: str | None = None) -> str:
    # 优先采用前端提供的非空型名，缺失时才根据代码补默认名称。
    if type_name and type_name.strip():
        return type_name.strip()
    return TYPE_CODE_NAME.get(type_code, "土型")


class TypeReport(BaseModel):
    # 单个五型的数据块，字段长度和去空白规则在下方校验。
    typeCode: int = Field(..., description="0金 1木 2水 3火，其他按土")
    typeName: str | None = Field(None, description="型名，如 水型")
    ratio: float = Field(..., ge=0, description="占比")
    feature: str = Field(..., min_length=1, description="总体特征")
    embody: str = Field(..., min_length=1, description="养护方向")
    viscera: str = Field(..., min_length=1, description="内脏")
    mood: str = Field(..., min_length=1, description="情绪")
    physique: str = Field(..., min_length=1, description="形体")
    extra: str = Field(..., min_length=1, description="其他表现")
    recommendText: str = Field(..., min_length=1, description="该型对应锅的介绍")

    @field_validator("feature", "embody", "viscera", "mood", "physique", "extra", "recommendText")
    @classmethod
    def strip_text(cls, value: str) -> str:
        # 报告文本统一去除首尾空白，禁止用纯空白绕过必填校验。
        text = value.strip()
        if not text:
            raise ValueError("字段不能为空")
        return text

    @property
    def resolved_name(self) -> str:
        # 输出和提示词统一使用解析后的型名。
        return resolve_type_name(self.typeCode, self.typeName)


class ReportPayload(BaseModel):
    # 一份完整报告：共用舌象 + 恰好五个互不重复的类型块。
    reportId: str = Field(..., min_length=1)
    tongue: str = Field(..., min_length=1, description="整份报告共用的一份舌象")
    solarTerm: str | None = Field(None, description="节气（选填，预留字段，暂不参与解读）")
    region: str | None = Field(None, description="地区（选填，预留字段，暂不参与解读）")
    types: list[TypeReport] = Field(..., min_length=5, max_length=5)

    @field_validator("reportId", "tongue")
    @classmethod
    def strip_required(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("字段不能为空")
        return text

    @field_validator("solarTerm", "region")
    @classmethod
    def strip_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        text = value.strip()
        return text or None

    @field_validator("types")
    @classmethod
    def unique_type_codes(cls, value: list[TypeReport]) -> list[TypeReport]:
        # 未知 typeCode 都归为土型，因此归一化后仍必须凑齐五种。
        codes = [item.typeCode if item.typeCode in TYPE_CODE_NAME else "earth" for item in value]
        if len(set(codes)) != 5:
            raise ValueError("types 必须包含金木水火土五型且互不重复")
        return value


class OverviewRequest(ReportPayload):
    # 总览请求沿用完整报告结构，stream 仅决定响应方式。
    stream: bool = False


class ChatRequest(BaseModel):
    # 追问只携带 reportId 和本轮问题，报告与历史由后端根据会话读取。
    reportId: str = Field(..., min_length=1)
    question: str = Field(..., min_length=1)
    stream: bool = False

    @field_validator("reportId", "question")
    @classmethod
    def strip_required(cls, value: str) -> str:
        text = value.strip()
        if not text:
            raise ValueError("字段不能为空")
        return text


class MessageItem(BaseModel):
    # 对话历史只保留用户和助手两种角色。
    role: Literal["user", "assistant"]
    content: str


class OverviewResponse(BaseModel):
    # 首次生成返回 mode=overview；同一报告再次打开返回 mode=history。
    reportId: str
    mode: Literal["overview", "history"]
    answer: str
    messages: list[MessageItem]


class ChatResponse(BaseModel):
    reportId: str
    answer: str
    messages: list[MessageItem]


class ErrorResponse(BaseModel):
    code: int
    message: str
