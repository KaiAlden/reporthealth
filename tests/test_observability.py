import hashlib
import json
import logging

from app.core.observability import (
    APP_LOG_FILE,
    ERROR_LOG_FILE,
    REQUEST_LOGGER_NAME,
    JsonFormatter,
    RequestTrace,
    configure_logging,
    shutdown_logging,
)
from tests.conftest import SAMPLE_REPORT


def start_overview(client):
    response = client.post("/api/report-interpret/overview", json=SAMPLE_REPORT)
    assert response.status_code == 200


def request_records(caplog):
    return [record for record in caplog.records if record.name == REQUEST_LOGGER_NAME]


def test_json_formatter_outputs_single_line_json():
    record = logging.LogRecord(
        name=REQUEST_LOGGER_NAME,
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="request.completed",
        args=(),
        exc_info=None,
    )
    record.fields = {"request_id": "req-1", "route": "chat", "duration_ms": 12.34}

    line = JsonFormatter().format(record)
    data = json.loads(line)

    assert "\n" not in line
    assert data["message"] == "request.completed"
    assert data["route"] == "chat"
    assert data["duration_ms"] == 12.34


def test_request_trace_logs_metadata_without_report_or_answer(caplog):
    caplog.set_level(logging.INFO, logger=REQUEST_LOGGER_NAME)
    trace = RequestTrace(route="chat", stream=True, report_id="report-001", model="demo-model")
    trace.record_first_delta()
    trace.stats.finish_reason = "stop"
    trace.stats.input_tokens = 100
    trace.stats.output_tokens = 33
    trace.mark_success("这是敏感回答正文，不应出现在日志中。")
    trace.emit()

    record = request_records(caplog)[-1]
    fields = record.fields
    serialized = json.dumps(fields, ensure_ascii=False)

    assert fields["status"] == "ok"
    assert fields["route"] == "chat"
    assert fields["stream"] is True
    assert fields["model"] == "demo-model"
    assert fields["output_chars"] == len("这是敏感回答正文，不应出现在日志中。")
    assert fields["finish_reason"] == "stop"
    assert fields["input_tokens"] == 100
    assert fields["output_tokens"] == 33
    assert fields["first_delta_ms"] is not None
    assert fields["report_ref"] == hashlib.sha256(b"report-001").hexdigest()[:12]
    assert "report-001" not in serialized
    assert "敏感回答" not in serialized


def test_chat_request_logs_stop_reason_and_output_length(client, caplog):
    caplog.set_level(logging.INFO, logger=REQUEST_LOGGER_NAME)
    start_overview(client)
    answer = "水型占39%，是当前报告的主导倾向。"
    client.fake_llm.next_chat_reply = answer
    client.fake_llm.next_finish_reason = "stop"
    client.fake_llm.next_input_tokens = 120
    client.fake_llm.next_output_tokens = 18

    response = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "report-001", "question": "水型是什么？"},
    )

    assert response.status_code == 200
    fields = request_records(caplog)[-1].fields
    assert fields["route"] == "chat"
    assert fields["stream"] is False
    assert fields["status"] == "ok"
    assert fields["output_chars"] == len(answer)
    assert fields["finish_reason"] == "stop"
    assert fields["input_tokens"] == 120
    assert fields["output_tokens"] == 18
    assert fields["hit_char_limit"] is False
    assert "answer" not in fields
    assert "content" not in fields


def test_request_log_marks_when_char_limit_is_hit(client, caplog):
    caplog.set_level(logging.INFO, logger=REQUEST_LOGGER_NAME)
    start_overview(client)
    client.fake_llm.next_chat_reply = "长" * 300
    client.fake_llm.next_finish_reason = "stop"

    response = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "report-001", "question": "解释一下。"},
    )

    assert response.status_code == 200
    fields = request_records(caplog)[-1].fields
    assert fields["hit_char_limit"] is True
    assert fields["output_chars"] == 150
    # 达到字符上限后主动关闭上游，通常读不到模型最后的 finish_reason。
    assert fields["finish_reason"] is None


def test_request_log_records_not_found_error(client, caplog):
    caplog.set_level(logging.INFO, logger=REQUEST_LOGGER_NAME)

    response = client.post(
        "/api/report-interpret/chat",
        json={"reportId": "missing", "question": "水型是什么？"},
    )

    assert response.status_code == 400
    fields = request_records(caplog)[-1].fields
    assert fields["status"] == "error"
    assert fields["error_type"] == "NotFoundError"
    assert fields["error_code"] == 400
    assert fields["output_chars"] is None


def test_configured_logging_writes_daily_files_without_terminal_output(capsys, tmp_path):
    logger = logging.getLogger(REQUEST_LOGGER_NAME)
    old_propagate = logger.propagate
    old_handlers = list(logger.handlers)
    log_dir = tmp_path / "log"
    configure_logging(log_dir)
    try:
        trace = RequestTrace(route="chat", stream=False, report_id="report-001")
        trace.mark_success("回答")
        trace.emit()
        try:
            raise RuntimeError("测试异常")
        except RuntimeError as exc:
            error_trace = RequestTrace(route="chat", stream=False, report_id="report-002")
            error_trace.mark_error(exc)
            error_trace.emit()
    finally:
        shutdown_logging()
        logger.propagate = old_propagate
        logger.handlers = old_handlers

    app_lines = (log_dir / APP_LOG_FILE).read_text(encoding="utf-8").splitlines()
    error_lines = (log_dir / ERROR_LOG_FILE).read_text(encoding="utf-8").splitlines()

    # 请求日志只写文件，不再向终端输出 JSON 摘要。
    assert capsys.readouterr().out == ""
    assert len(app_lines) == 2
    assert len(error_lines) == 1
    assert json.loads(app_lines[0])["status"] == "ok"
    assert json.loads(app_lines[1])["status"] == "error"
    error_data = json.loads(error_lines[0])
    assert error_data["status"] == "error"
    assert "RuntimeError" in error_data["traceback"]
