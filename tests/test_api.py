from tests.conftest import SAMPLE_REPORT


def test_overview_then_reopen_returns_history(client):
    # 首次使用生成总览，同一 reportId 再次打开只返回已保存历史。
    first = client.post("/api/report-interpret/overview", json=SAMPLE_REPORT)
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["mode"] == "overview"
    assert first_data["answer"] == "这是总览"
    assert len(first_data["messages"]) == 1

    second = client.post("/api/report-interpret/overview", json=SAMPLE_REPORT)
    assert second.status_code == 200
    second_data = second.json()
    assert second_data["mode"] == "history"
    assert second_data["messages"][0]["content"] == "这是总览"
    assert client.fake_llm.calls == 1


def test_chat_keeps_multi_turn_memory(client):
    # 每轮对话应追加 user/assistant 两条消息，历史不丢。
    client.post("/api/report-interpret/overview", json=SAMPLE_REPORT)
    first = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "report-001", "question": "水型代表什么？"},
    )
    assert first.status_code == 200
    assert first.json()["answer"] == "回答：水型代表什么？"
    assert len(first.json()["messages"]) == 3

    second = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "report-001", "question": "那养护方向呢？"},
    )
    assert second.status_code == 200
    assert len(second.json()["messages"]) == 5


def test_chat_requires_overview_first(client):
    # 未建立报告会话就追问，应被业务层拒绝。
    response = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "missing", "question": "水型代表什么？"},
    )
    assert response.status_code == 400
    assert "请先调用总览接口" in response.json()["message"]


def test_overview_rejects_incomplete_types(client):
    # 总览要求完整五型，少一个类型即参数校验失败。
    payload = dict(SAMPLE_REPORT)
    payload["types"] = SAMPLE_REPORT["types"][:4]
    response = client.post("/api/report-interpret/overview", json=payload)
    assert response.status_code == 400


def test_stream_overview(client):
    # 流式总览返回 SSE，内容包含正文和 done 结束事件。
    response = client.post(
        "/api/report-interpret/overview",
        json={**SAMPLE_REPORT, "stream": True},
    )
    assert response.status_code == 200
    assert "text/event-stream" in response.headers["content-type"]
    assert "这是总览" in response.text
    assert '"done": true' in response.text
