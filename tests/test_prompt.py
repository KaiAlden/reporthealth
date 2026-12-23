from app.core.prompt import build_chat_messages, build_overview_messages
from app.schemas import ReportPayload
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
    assert "绝对不要以“根据您的AI辨体报告”或类似套话开头" in system
    assert "严禁自行发散列举食材、食谱、茶饮或忌口清单" in system
    assert "不得输出任何网址、链接" in system
    assert "https://" not in text
    assert "ctext.org" not in text
