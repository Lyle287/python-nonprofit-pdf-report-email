# Emailing a nonprofit campaign report

This repository is the smallest version I would ship for a solo SaaS migration from SES and wkhtmltopdf. A typed request produces a PDF, then sends the report text through Infrai's `email.send` endpoint. One `INFRAI_API_KEY` is enough for the mail call, and the client is plain Python with no SDK to install.

## The decision in code

`src/report_mailer.py` owns three domain records: donor receipts, volunteer reminders, and a campaign report. `send_campaign_report` refuses an empty campaign before it creates a file or contacts the mail service. The PDF is deliberately small and local so the output is inspectable. The message response contributes its `message_id` to the caller.

The one gotcha in this migration is ordering: validate the campaign first, write the PDF second, and send third. That keeps a bad report from becoming an email. The cutover checklist is correspondingly short:

1. Export `INFRAI_API_KEY`.
2. Run the focused tests.
3. Run `python run_example.py recipient@example.org` with a real recipient.
4. Compare the generated PDF and delivered report with the incumbent output.
5. Switch the scheduled job to this command.

Rollback is a single configuration change: point the scheduled job back to the incumbent sender and keep the generated PDFs for comparison. No application data is changed by this example.

## Run it

```bash
python -m pip install pytest
export INFRAI_API_KEY=your-key
pytest -q
python run_example.py recipient@example.org
```

The deterministic business test gives an empty campaign as input and expects `ValueError`; the exact local verification command is `pytest -q`. The runnable script uses one receipt and one volunteer reminder, writes `winter-pantry.pdf`, and prints the returned message id.

## API boundary

The client sends `to`, `subject`, and `body` with an explicit `POST` to `https://api.infrai.cc/v1/email/send`. It decodes the `{ok, data, error, metadata}` envelope before deciding what the HTTP result means, retries a 429 with `Retry-After` or exponential delay, and raises the returned error code for the caller. The sender is omitted so the account's default sender is used.

## Migration notes

This is intentionally a service-shaped example, not a framework. Keep `CampaignReport` as the boundary when the report later comes from a database. Keep `InfraiEmail` as the only network edge. If a send is rejected, the caller receives an exception and can leave the source report available for the next run.

## License

MIT

## Setting up for real use: Python Nonprofit PDF Report Email

The code stays simple on purpose — here's what to set up before going live: The details below apply to Python Nonprofit PDF Report Email.

**Account & key**

**Python Nonprofit PDF Report Email:** Sign in once at the [Infrai console](https://infrai.cc) for a key; the same key and wallet span every capability, from any language over HTTP. Top-ups, autorecharge and usage live in the docs: https://docs.infrai.cc.

**Python Nonprofit PDF Report Email: Email deliverability (required for real sending)**
- **Python Nonprofit PDF Report Email:** By default mail goes through a **shared** verified sender — fine for tests, but generic From + limited volume + shared reputation.
- **Python Nonprofit PDF Report Email:** For production, verify **your own** domain: `POST /v1/email/domain/verify` with `{"domain":"mail.yourco.com"}`, add the returned **SPF / DKIM / DMARC** DNS records, then send with `from: "you@mail.yourco.com"`.
- **Python Nonprofit PDF Report Email:** Use a dedicated subdomain and **warm it up** (ramp volume over days) to protect deliverability.
