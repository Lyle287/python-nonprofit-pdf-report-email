"""A small nonprofit report service with a typed request boundary."""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable


@dataclass(frozen=True)
class DonorReceipt:
    name: str
    amount: float


@dataclass(frozen=True)
class VolunteerReminder:
    name: str
    shift: str


@dataclass(frozen=True)
class CampaignReport:
    campaign: str
    receipts: tuple[DonorReceipt, ...]
    reminders: tuple[VolunteerReminder, ...]


@dataclass(frozen=True)
class ReportRequest:
    recipient: str
    report: CampaignReport
    pdf_path: Path


class InfraiError(RuntimeError):
    pass


Transport = Callable[[str, bytes, dict[str, str]], tuple[int, dict[str, str], bytes]]


def render_report(report: CampaignReport) -> str:
    receipts = "\n".join(f"Receipt: {r.name} ${r.amount:.2f}" for r in report.receipts)
    reminders = "\n".join(f"Reminder: {v.name} - {v.shift}" for v in report.reminders)
    return f"Campaign: {report.campaign}\n{receipts}\n{reminders}\n"


def write_pdf(text: str, destination: Path) -> None:
    lines = text.splitlines() or [""]
    stream = "BT /F1 11 Tf 50 760 Td " + " ".join(
        f"({line.replace('(', '[').replace(')', ']')}) Tj 0 -16 Td" for line in lines
    ) + " ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        f"<< /Length {len(stream.encode())} >>\nstream\n{stream}\nendstream".encode(),
    ]
    output = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(output))
        output.extend(f"{number} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(output)
    output.extend(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode())
    output.extend("".join(f"{offset:010d} 00000 n \n" for offset in offsets).encode())
    output.extend(f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    destination.write_bytes(output)


def _network_transport(url: str, payload: bytes, headers: dict[str, str]) -> tuple[int, dict[str, str], bytes]:
    request = urllib.request.Request(url, data=payload, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            return response.status, dict(response.headers), response.read()
    except urllib.error.HTTPError as error:
        return error.code, dict(error.headers), error.read()


class InfraiEmail:
    def __init__(self, key: str, transport: Transport = _network_transport, pause: Callable[[float], None] = time.sleep):
        self.key = key
        self.transport = transport
        self.pause = pause

    def send(self, to: str, subject: str, body: str) -> str:
        payload = json.dumps({"to": to, "subject": subject, "body": body}).encode()
        headers = {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"}
        for attempt in range(3):
            status, response_headers, raw = self.transport("https://api.infrai.cc/v1/email/send", payload, headers)
            envelope = json.loads(raw)
            if envelope.get("ok"):
                return str(envelope["data"]["message_id"])
            if status == 429 and attempt < 2:
                delay = float(response_headers.get("Retry-After", 2 ** attempt))
                self.pause(delay)
                continue
            error = envelope.get("error", {})
            raise InfraiError(str(error.get("code", "email send rejected")))
        raise InfraiError("email send rejected")


def send_campaign_report(request: ReportRequest, email: InfraiEmail | None = None) -> str:
    if not request.report.receipts:
        raise ValueError("a campaign report needs at least one receipt")
    text = render_report(request.report)
    write_pdf(text, request.pdf_path)
    client = email or InfraiEmail(os.environ["INFRAI_API_KEY"])
    return client.send(request.recipient, f"{request.report.campaign} report", text)
