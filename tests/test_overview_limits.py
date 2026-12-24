import json

from app.core.prompt import build_overview_messages
from app.core.limits import (
    MAX_OVERVIEW_ANSWER_CHARS,
    fit_overview_text,
    next_sentence_end,
)
from app.schemas import ReportPayload
from tests.conftest import SAMPLE_REPORT


def sse_payloads(text: str) -> list[dict]:
    return [
        json.loads(line[5:].strip())
        for line in text.splitlines()
        if line.startswith("data:")
    ]


def test_overview_prompt_has_total_target_and_section_budgets():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    system = build_overview_messages(report)[0]["content"]

    assert "总览正文目标 450–650 字符，任何情况不得超过 800 字符" in system
    assert "开头与五型占比总括不超过 60 字符" in system
    assert "舌象，不超过 50 字符" in system
    assert "主导型不超过 150 字符" in system
    assert "每型不超过 80 字符" in system
    assert "每型不超过 40 字符" in system
    assert "综合养护" in system and "不超过 80 字符" in system
    assert "结尾说明可以继续追问本报告相关内容，不超过 25 字符" in system
    assert "概括一句并入该型解读，不另设商品汇总" in system
    assert "不要主动提示点击【查看商品/菜品信息】" in system
    assert "五型都要解读" in system
    assert "根据您的AI辨体报告" in system


def test_fit_overview_text_cuts_at_last_complete_sentence():
    sentence = "甲" * 89 + "。"
    text = sentence * 12

    fitted = fit_overview_text(text)

    assert len(text) > MAX_OVERVIEW_ANSWER_CHARS
    assert fitted == sentence * 8
    assert len(fitted) == 720
    assert fitted.endswith("。")
    assert len(fitted) <= MAX_OVERVIEW_ANSWER_CHARS


def test_fit_overview_text_falls_back_to_ellipsis_without_punctuation():
    text = "乙" * 1000

    fitted = fit_overview_text(text)

    assert len(fitted) == MAX_OVERVIEW_ANSWER_CHARS
    assert fitted == "乙" * 799 + "…"


def test_sentence_end_keeps_trailing_quote():
    assert next_sentence_end("他说“平气无过。”接下来") == 9


def test_non_stream_overview_is_limited_and_saved(client):
    sentence = "甲" * 89 + "。"
    source = sentence * 12
    client.fake_llm.next_overview_reply = source

    response = client.post("/api/report-interpret/overview", json=SAMPLE_REPORT)

    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == sentence * 8
    assert len(data["answer"]) == 720
    assert data["messages"][0]["content"] == data["answer"]
    assert client.fake_repo.records["report-001"].messages[0].content == data["answer"]


def test_stream_overview_keeps_complete_sentences_and_stops_upstream(client):
    sentence = "甲" * 89 + "。"
    source = sentence * 12
    client.fake_llm.next_overview_reply = source

    response = client.post(
        "/api/report-interpret/overview",
        json={**SAMPLE_REPORT, "stream": True},
    )

    assert response.status_code == 200
    payloads = sse_payloads(response.text)
    deltas = [item["delta"] for item in payloads if "delta" in item]
    answer = "".join(deltas)
    assert answer == sentence * 8
    assert len(answer) <= MAX_OVERVIEW_ANSWER_CHARS
    assert answer.endswith("。")
    assert payloads[-1]["done"] is True
    assert payloads[-1]["answer"] == answer
    assert len(payloads[-1]["messages"]) == 1
    # 第九句尚未结束就超过剩余的 80 字符，不等句号即可关闭上游。
    assert client.fake_llm.last_yielded == 801
    assert client.fake_llm.last_yielded < len(source)


def test_stream_overview_caps_runaway_single_sentence(client):
    source = "丙" * 1000
    client.fake_llm.next_overview_reply = source

    response = client.post(
        "/api/report-interpret/overview",
        json={**SAMPLE_REPORT, "stream": True},
    )

    assert response.status_code == 200
    answer = sse_payloads(response.text)[-1]["answer"]
    assert len(answer) == MAX_OVERVIEW_ANSWER_CHARS
    assert answer == "丙" * 799 + "…"
    assert client.fake_llm.last_yielded < len(source)
