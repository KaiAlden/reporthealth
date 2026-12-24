from app.core.constants import (
    FALLBACK_REFERENCE,
    MEDICAL_SAFETY_REFERENCE,
    PRODUCT_GUIDE_REFERENCE,
)
from app.core.knowledge import CORE_THEORY_BASELINE
from app.core.prompt import build_chat_messages, build_overview_messages
from app.schemas import MessageItem, ReportPayload
from tests.conftest import SAMPLE_REPORT


def test_overview_prompt_covers_five_types_without_solar_or_region():
    report = ReportPayload.model_validate(
        {**SAMPLE_REPORT, "solarTerm": "冬至", "region": "华东长江以北"}
    )
    assert report.solarTerm == "冬至"
    assert report.region == "华东长江以北"
    messages = build_overview_messages(report)
    content = messages[1]["content"]
    system = messages[0]["content"]
    for name in ["金型", "木型", "水型", "火型", "土型"]:
        assert name in content
    assert "冬至" not in content
    assert "华东长江以北" not in content
    assert "不要主动提示点击【查看商品/菜品信息】" in system
    assert "五型都要解读" in system
    assert "根据您的AI辨体报告" in system
    assert "不得输出任何网址、链接" in system


def test_chat_prompt_skips_overview_opening_and_forbids_links():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    messages = build_chat_messages(report, [], "水型的养护方向是什么？")
    system = messages[0]["content"]
    text = "\n".join(item["content"] for item in messages)
    assert "也不要以“根据您的AI辨体报告”之类的套话开头" in system
    assert "严禁自行推荐食材、食谱、茶饮或忌口清单" in system
    assert "不得输出任何网址、链接" in system
    assert "https://" not in text
    assert "ctext.org" not in text


def test_chat_prompt_uses_single_call_guidance_without_intent_tags():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    messages = build_chat_messages(report, [], "水型是什么？")
    system = messages[0]["content"]

    assert "INTENT" not in system
    assert "report_explain" not in system
    assert "不要输出“意图”、分类标签或 JSON" in system
    assert PRODUCT_GUIDE_REFERENCE in system
    assert MEDICAL_SAFETY_REFERENCE in system
    assert FALLBACK_REFERENCE in system
    assert "必须保留模块名【查看商品/菜品信息】" in system
    assert "不能凭报告判断个体是否适用、不能诊断或承诺疗效、建议咨询医生等专业人士" in system
    assert "正文不超过150字符（含标点）" in system
    assert "以完整、准确说清为原则，说完即止，不凑字数" in system
    assert "参考话术" in system
    assert "禁止增删改" not in system
    assert "逐字一致" not in system
    # 公共底线只写一遍，避免同一规则在提示词里多处重复。
    assert system.count("不要把报告内容说成疾病诊断") == 1
    assert system.count("不得输出任何网址、链接") == 1


def test_chat_prompt_only_keeps_recent_history():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    history = [
        MessageItem(
            role="user" if index % 2 == 0 else "assistant",
            content=f"历史记录{index:02d}",
        )
        for index in range(12)
    ]

    messages = build_chat_messages(
        report,
        history,
        "当前问题",
        max_history_messages=4,
    )
    text = "\n".join(item["content"] for item in messages)

    for index in range(8, 12):
        assert f"历史记录{index:02d}" in text
    for index in range(8):
        assert f"历史记录{index:02d}" not in text


def test_chat_prompt_uses_shared_theory_and_keeps_report_assessment_out_of_safety():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    messages = build_chat_messages(report, [], "我这种检测结果健康吗？")
    system = messages[0]["content"]

    assert CORE_THEORY_BASELINE in system
    assert "《素问·六节藏象论》讲“平气”无太过、无不及" in CORE_THEORY_BASELINE
    assert "《素问·生气通天论》讲“阴平阳秘，精神乃治”" in CORE_THEORY_BASELINE
    assert "不是疾病分类" in CORE_THEORY_BASELINE
    assert "不是健康评分" in CORE_THEORY_BASELINE
    assert "不等同于医学诊断" in system
    assert "准确引用理论参考中的一处篇名及对应原则" in system
    assert "不下“很健康”“没病”“没有健康风险”等保证或排除性结论" in system
    assert "优先只给安全说明" in system


def test_overview_prompt_does_not_add_chat_theory_baseline():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    messages = build_overview_messages(report)

    assert CORE_THEORY_BASELINE not in "\n".join(item["content"] for item in messages)
