from app.core.constants import (
    FALLBACK_REFERENCE,
    MEDICAL_SAFETY_REFERENCE,
    PRODUCT_GUIDE_REFERENCE,
)
from app.core.knowledge import (
    CORE_THEORY_BASELINE,
    format_knowledge_reference,
    select_knowledge_cards,
)
from app.core.limits import DEFAULT_CHAT_HISTORY_MESSAGES
from app.core.ranking import format_ratio_summary, format_role_summary
from app.schemas import MessageItem, ReportPayload, TypeReport

# 总览与追问共用的身份、依据和安全底线，只维护这一份。
_COMMON_RULES = """你是检测报告解读助手，只围绕当前这一份报告作答。
只依据本轮给定的报告、随附资料和对话上下文作答，不编造未提供的指标或事实，不对比其他报告，不结合节气或地区。
不要把报告内容说成疾病诊断，不替代就医，不承诺疗效。
如需说明理论出处，只写《黄帝内经》及具体篇名，不得输出任何网址、链接、markdown 链接。"""


def _format_type_block(item: TypeReport) -> str:
    # 将单型字段排成固定文本块，方便模型逐项引用且保持报告原值不变。
    return (
        f"【{item.resolved_name} | typeCode={item.typeCode} | 占比 {item.ratio:g}%】\n"
        f"总体特征：{item.feature}\n"
        f"养护方向：{item.embody}\n"
        f"内脏：{item.viscera}\n"
        f"情绪：{item.mood}\n"
        f"形体：{item.physique}\n"
        f"其他表现：{item.extra}\n"
        f"对应锅介绍：{item.recommendText}"
    )


def format_report(report: ReportPayload) -> str:
    type_blocks = "\n\n".join(_format_type_block(item) for item in report.types)
    return (
        f"报告ID：{report.reportId}\n"
        f"舌象：{report.tongue}\n"
        f"五型占比：{format_ratio_summary(report.types)}\n"
        f"{format_role_summary(report.types)}\n\n"
        f"{type_blocks}"
    )


def build_overview_messages(report: ReportPayload) -> list[dict[str, str]]:
    # 总览只需要五型解读的总预算，不注入追问理论卡，避免额外拉长输入。
    system_prompt = f"""{_COMMON_RULES}
总览必须以“根据您的AI辨体报告”开场。
总览正文目标 450–650 字符，任何情况不得超过 800 字符（含标点）。字数安排优先服从总上限：
1. 开头与五型占比总括不超过 60 字符，先总括占比，点明主导型和兼夹型。
2. 单独解读整份报告共用的舌象，不超过 50 字符。
3. 五型都要解读，不能只讲一型。篇幅按占比分配：主导型不超过 150 字符；占比不低于 20% 的非主导型为兼夹型，每型不超过 80 字符；其余轻度型每型不超过 40 字符，只作提醒。
4. 每一型依据该型的总体特征、养护方向、内脏、情绪、形体、其他表现来写，商品只介绍该型 recommendText 中的锅，概括一句并入该型解读，不另设商品汇总，不整段复述 recommendText。不要主动提及锅以外的商品或菜品，也不要主动提示点击【查看商品/菜品信息】。
5. 综合养护以主导型为主，兼顾兼夹型，轻度型只作提醒，不超过 80 字符。
6. 结尾说明可以继续询问本报告相关内容，不超过 25 字符。
7. 用简洁中文，适合侧边栏阅读，不复读报告全文；不用长列表、表格或重复字段。"""

    user_prompt = (
        "请根据下面这份当前检测报告生成总览：\n\n"
        f"{format_report(report)}"
    )
    return [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]


def build_chat_messages(
    report: ReportPayload,
    history: list[MessageItem],
    question: str,
    *,
    max_history_messages: int = DEFAULT_CHAT_HISTORY_MESSAGES,
) -> list[dict[str, str]]:
    # 不再让模型输出意图标签；由模型在内部判断情况，按下面规则直接给出答复。
    system_prompt = f"""{_COMMON_RULES}
直接给用户答复，不要输出“意图”、分类标签或 JSON，也不要以“根据您的AI辨体报告”之类的套话开头。
不复述问题、不重复总览、不使用长列表。

【回答方式】
1. 报告事实、解读和整体评价：只答所问。解释时先给结论，再用报告中的1–2个依据说明；评价整体结果时，先说明这是体质倾向、不等同于医学诊断，再结合主导型、兼夹型、占比或舌象，并准确引用理论参考中的一处篇名及对应原则，最后用一句给出养护重点；不下“很健康”“没病”“没有健康风险”等保证或排除性结论。报告或资料没有提供的，直说未提供，不推断。只问五行概念、理论或出处时，仅使用知识卡和理论参考，不套成个人指标。
2. 饮食或商品推荐：只依据各型 recommendText 推荐对应的锅，以主导型为主，可简要带过兼夹型。严禁自行推荐食材、食谱、茶饮或忌口清单。
3. 报告未提供的其他商品、菜品、食谱、价格、购买或优惠信息：只给页面引导，不补充商品细节。必须保留模块名【查看商品/菜品信息】，其余措辞可自然调整。参考话术：{PRODUCT_GUIDE_REFERENCE}
4. 涉及具体疾病诊断、治疗、疗效承诺，或用药、孕产、儿童、慢性病等特定情形下能否食用、能否使用：优先只给安全说明，不补充推荐。必须表达清楚：不能凭报告判断个体是否适用、不能诊断或承诺疗效、建议咨询医生等专业人士。参考话术：{MEDICAL_SAFETY_REFERENCE}
5. 与当前报告及五行知识无关：简短说明只能回答当前报告和五行相关问题，并引导用户提出相关问题。参考话术：{FALLBACK_REFERENCE}

【理论参考】
{CORE_THEORY_BASELINE}

【表达要求】
用简短中文，先结论后依据，正文不超过150字符（含标点），以完整、准确说清为原则，说完即止，不凑字数。确有多个诉求时合并回答，总长仍不得超过150字符；同时问报告问题和未提供的商品信息时，先答报告部分，再附简短引导。参考话术也计入上限。"""

    messages: list[dict[str, str]] = [
        {"role": "system", "content": system_prompt},
        {
            "role": "user",
            "content": "以下是当前检测报告，后续问题都基于这份报告：\n\n" + format_report(report),
        },
        {
            "role": "assistant",
            "content": "我已阅读当前报告，会只围绕这份报告进行解读。",
        },
    ]
    # 只补充与问题主题命中且不重复的知识卡，完整底稿不直接进入提示词。
    knowledge_cards = select_knowledge_cards(question)
    if knowledge_cards:
        messages.append(
            {
                "role": "system",
                "content": format_knowledge_reference(knowledge_cards),
            }
        )
    # 只带最近若干条历史，避免长对话拖慢首字；当前报告已在上面单独注入。
    recent_history = history[-max_history_messages:] if max_history_messages > 0 else []
    for item in recent_history:
        messages.append({"role": item.role, "content": item.content})
    # 历史消息之后才放本轮问题，模型会以最后一条 user 消息作为当前问题。
    messages.append({"role": "user", "content": question})
    return messages
