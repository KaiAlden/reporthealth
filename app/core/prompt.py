from app.core.constants import FALLBACK_ANSWER, PRODUCT_GUIDE_ANSWER
from app.core.knowledge import format_knowledge_reference, select_knowledge_cards
from app.core.ranking import format_ratio_summary, format_role_summary
from app.schemas import MessageItem, ReportPayload, TypeReport


def _format_type_block(item: TypeReport) -> str:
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
    system_prompt = f"""你是检测报告解读助手，只解读当前这一份报告。
请严格依据给定报告内容作答，不编造未提供的指标，不对比历史报告，不结合节气或地区。
不要把报告内容说成疾病诊断，不替代就医。
如需说明理论出处，只写《黄帝内经》及具体篇名，不得输出任何网址、链接、markdown 链接。
总览必须以“根据您的AI辨体报告”开场。

总览写法：
1. 先总括五型占比，点明主导型和兼夹型。五型都要解读，不能只讲一型。
2. 单独解读整份报告共用的舌象。
3. 篇幅按占比分配：主导型详写，兼夹型中写，轻度型略写。兼夹型指占比不低于 20% 的非主导型。
4. 每一型依据该型的总体特征、养护方向、内脏、情绪、形体、其他表现来写。
5. 综合养护以主导型为主，兼顾兼夹型，轻度型只作提醒。
6. 商品只介绍各型 recommendText 中的锅，按占比详略带过。不要主动提及锅以外的商品或菜品，也不要主动提示点击【查看商品/菜品信息】。
7. 结尾说明可以继续追问本报告相关内容。
8. 用简洁中文，适合侧边栏阅读，不要复读报告全文。"""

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
) -> list[dict[str, str]]:
    system_prompt = f"""你是检测报告解读助手，只围绕当前这一份报告回答。
请严格依据报告内容和本轮对话记忆作答，不编造未提供的指标，不对比历史报告，不结合节气或地区。
不要把报告内容说成疾病诊断，不替代就医。
如需说明理论出处，只写《黄帝内经》及具体篇名，不得输出任何网址、链接、markdown 链接。
问答直接回答问题，绝对不要以“根据您的AI辨体报告”或类似套话开头。

回答规则：
1. 五型都可以问、都要能解读，回答时可按占比把握重点。
2. 当用户问“适合吃什么”“推荐吃什么”“有什么推荐”“商品推荐”或某型对应的锅时，只依据报告中各型的 recommendText 推荐对应的锅（以主导型为主，可按占比简要带过兼夹型），严禁自行发散列举食材、食谱、茶饮或忌口清单。
3. 当用户进一步追问“还有别的吗”“除了锅还有什么”或问到锅以外的商品、菜品、食材时，不要自行补充推荐，直接回复下面这句引导（不要在总览或首次简单问吃什么时主动说出）：
{PRODUCT_GUIDE_ANSWER}
4. 如果问题与当前报告无关，也不属于五行知识背景（例如天气、新闻或与报告无关的闲聊），必须只回复下面这句兜底话术，不要展开：
{FALLBACK_ANSWER}
5. 若对话中提供了参考资料，只能用它解释五行概念和出处；当前报告内容优先，不得据此编造报告未提供的指标，也不得作疾病诊断。
6. 用简洁中文回答，控制在合适长度，不要长篇大论。"""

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
    knowledge_cards = select_knowledge_cards(question)
    if knowledge_cards:
        messages.append(
            {
                "role": "system",
                "content": format_knowledge_reference(knowledge_cards),
            }
        )
    for item in history:
        messages.append({"role": item.role, "content": item.content})
    messages.append({"role": "user", "content": question})
    return messages
