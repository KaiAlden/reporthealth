from app.core.knowledge import CORE_THEORY_BASELINE, select_knowledge_cards
from app.core.prompt import build_chat_messages, build_overview_messages
from app.schemas import ReportPayload
from tests.conftest import SAMPLE_REPORT


def card_keys(question: str) -> list[str]:
    return [card.key for card in select_knowledge_cards(question)]


def test_common_question_selects_common_card():
    assert card_keys("什么是五行？你们的资料来自哪里？是否权威？") == ["common"]


def test_specific_type_synonym_selects_type_card():
    assert card_keys("水行是什么意思？") == ["water"]
    assert card_keys("金型对应哪个脏腑？") == ["metal"]
    assert card_keys("木行和肝是什么关系？") == ["wood"]
    assert card_keys("火型对应心吗？") == ["fire"]
    assert card_keys("土型是什么意思？") == ["earth"]


def test_balance_principles_are_in_core_baseline_not_duplicate_cards():
    assert card_keys("五行每项越平均越好吗？") == []
    assert card_keys("低占比的需要补吗？") == []
    assert "不是越平均越好" in CORE_THEORY_BASELINE
    assert "低占比不等于需要进补" in CORE_THEORY_BASELINE


def test_unrelated_question_selects_no_card():
    assert card_keys("今天天气怎么样？") == []
    assert card_keys("养护方向是什么？") == []


def test_chat_injects_knowledge_only_when_matched():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    matched = build_chat_messages(report, [], "什么是五行？资料来自哪里？")
    matched_text = "\n".join(item["content"] for item in matched)
    assert "以下为五行知识背景参考资料" in matched_text
    assert "黄帝内经" in matched_text
    assert "出处只写篇名，不得输出任何网址或链接" in matched_text
    assert "https://" not in matched_text
    assert "ctext.org" not in matched_text

    unmatched = build_chat_messages(report, [], "养护方向是什么？")
    unmatched_text = "\n".join(item["content"] for item in unmatched)
    assert "以下为五行知识背景参考资料" not in unmatched_text


def test_overview_does_not_inject_knowledge():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    messages = build_overview_messages(report)
    assert len(messages) == 2
    assert "参考资料" not in "\n".join(item["content"] for item in messages)
