from app.core.ranking import classify_types
from app.schemas import ReportPayload
from tests.conftest import SAMPLE_REPORT


def test_classify_types_by_ratio():
    report = ReportPayload.model_validate(SAMPLE_REPORT)
    groups = classify_types(report.types)
    assert [item.resolved_name for item in groups["dominant"]] == ["水型"]
    assert [item.resolved_name for item in groups["secondary"]] == ["火型", "木型"]
    assert [item.resolved_name for item in groups["mild"]] == ["金型", "土型"]
