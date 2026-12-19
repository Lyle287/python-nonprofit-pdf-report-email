from pathlib import Path

import pytest

from src.report_mailer import CampaignReport, DonorReceipt, InfraiEmail, ReportRequest, send_campaign_report


def test_empty_campaign_is_rejected_before_email(tmp_path: Path) -> None:
    report = CampaignReport("Quiet month", (), ())
    with pytest.raises(ValueError, match="at least one receipt"):
        send_campaign_report(ReportRequest("person@example.org", report, tmp_path / "report.pdf"), InfraiEmail("test-key"))


def test_report_writes_pdf_and_returns_message_id(tmp_path: Path) -> None:
    calls = []

    def transport(url, payload, headers):
        calls.append((url, payload, headers))
        return 200, {}, b'{"ok": true, "data": {"message_id": "msg-123"}}'

    report = CampaignReport("Food drive", (DonorReceipt("Ari", 20.0),), ())
    path = tmp_path / "report.pdf"
    result = send_campaign_report(ReportRequest("person@example.org", report, path), InfraiEmail("test-key", transport))
    assert result == "msg-123"
    assert path.read_bytes().startswith(b"%PDF-1.4")
    assert b"Food drive" in calls[0][1]
