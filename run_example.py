import argparse
from pathlib import Path

from src.report_mailer import CampaignReport, DonorReceipt, ReportRequest, VolunteerReminder, send_campaign_report


parser = argparse.ArgumentParser(description="Send the example campaign report")
parser.add_argument("recipient", help="email address that should receive the report")
args = parser.parse_args()

report = CampaignReport(
    campaign="Winter pantry",
    receipts=(DonorReceipt("Mina Chen", 75.0),),
    reminders=(VolunteerReminder("Sam Lee", "Saturday 09:00"),),
)
message_id = send_campaign_report(ReportRequest(args.recipient, report, Path("winter-pantry.pdf")))
print(f"sent message {message_id}; PDF written to winter-pantry.pdf")
