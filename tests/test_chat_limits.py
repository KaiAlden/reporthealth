import json

import pytest

from app.core.constants import (
    FALLBACK_REFERENCE,
    MEDICAL_SAFETY_REFERENCE,
    PRODUCT_GUIDE_REFERENCE,
)
from app.core.limits import MAX_CHAT_ANSWER_CHARS
from tests.conftest import SAMPLE_REPORT


def sse_payloads(text: str) -> list[dict]:
    return [
        json.loads(line[5:].strip())
        for line in text.splitlines()
        if line.startswith("data:")
    ]


def start_overview(client):
    response = client.post("/api/report-interpret/overview", json=SAMPLE_REPORT)
    assert response.status_code == 200


@pytest.mark.parametrize(
    "reference",
    [PRODUCT_GUIDE_REFERENCE, MEDICAL_SAFETY_REFERENCE, FALLBACK_REFERENCE],
)
def test_reference_replies_fit_the_character_limit(reference):
    assert MAX_CHAT_ANSWER_CHARS == 200
    assert len(reference) <= MAX_CHAT_ANSWER_CHARS


def test_chat_streams_answer_without_any_classification_prefix(client):
    start_overview(client)
    answer = "水型占39%，是当前报告的主导倾向。"
    client.fake_llm.next_chat_reply = answer

    response = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "report-001", "question": "水型是什么？", "stream": True},
    )

    assert response.status_code == 200
    payloads = sse_payloads(response.text)
    deltas = [item["delta"] for item in payloads if "delta" in item]
    assert "".join(deltas) == answer
    assert "INTENT" not in response.text
    assert payloads[-1]["done"] is True
    assert payloads[-1]["answer"] == answer
    assert payloads[-1]["messages"][-1]["content"] == answer


def test_streaming_chat_answer_never_exceeds_the_character_limit(client):
    start_overview(client)
    long_answer = "长" * 200
    client.fake_llm.next_chat_reply = long_answer

    response = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "report-001", "question": "解释一下。", "stream": True},
    )

    assert response.status_code == 200
    payloads = sse_payloads(response.text)
    deltas = [item["delta"] for item in payloads if "delta" in item]
    expected = long_answer[:MAX_CHAT_ANSWER_CHARS]
    assert "".join(deltas) == expected
    assert len("".join(deltas)) == MAX_CHAT_ANSWER_CHARS
    assert payloads[-1]["answer"] == expected
    assert payloads[-1]["messages"][-1]["content"] == expected
    assert client.fake_repo.records["report-001"].messages[-1].content == expected
    assert client.fake_llm.last_yielded == MAX_CHAT_ANSWER_CHARS


def test_non_stream_chat_answer_is_hard_limited_to_the_character_limit(client):
    start_overview(client)
    long_answer = "答" * 180
    client.fake_llm.next_chat_reply = long_answer

    response = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "report-001", "question": "解释一下。"},
    )

    assert response.status_code == 200
    answer = response.json()["answer"]
    assert answer == long_answer[:MAX_CHAT_ANSWER_CHARS]
    assert len(answer) <= MAX_CHAT_ANSWER_CHARS
    assert client.fake_llm.last_yielded == MAX_CHAT_ANSWER_CHARS


def test_chat_uses_configured_model_and_output_limit(client):
    start_overview(client)
    client.post(
        "/api/report-interpret/chat",
        json={"reportId": "report-001", "question": "水型是什么？"},
    )

    options = client.fake_llm.requests[-1]["options"]
    assert options["model"] is None
    assert options["max_tokens"] == 450
