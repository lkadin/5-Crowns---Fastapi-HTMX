import smtplib

from email_service import EmailService


class CapturingSMTP:
    def __init__(self, server, port):
        self.server = server
        self.port = port
        self.message = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False

    def starttls(self):
        return None

    def login(self, username, password):
        return None

    def send_message(self, message):
        self.message = message


def test_room_email_escapes_html_room_name(monkeypatch):
    monkeypatch.setenv("SENDER_EMAIL", "sender@example.com")
    monkeypatch.setenv("SENDER_PASSWORD", "password")
    monkeypatch.setenv("SMTP_SERVER", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")

    captured = {}

    def capturing_smtp(server, port):
        smtp = CapturingSMTP(server, port)
        captured["smtp"] = smtp
        return smtp

    monkeypatch.setattr(smtplib, "SMTP", capturing_smtp)

    service = EmailService()
    import asyncio

    result = asyncio.run(
        service.send_room_created_notification(
            recipient_email="recipient@example.com",
            room_name='<img src=x onerror="alert(1)">',
            room_id="room-id",
            creator_name='<script>alert("creator")</script>',
            base_url="http://localhost:8000",
        )
    )

    assert result is True
    message = captured["smtp"].message
    assert message is not None
    payload = message.get_payload()
    assert isinstance(payload, list)
    html_part = next(
        part
        for part in payload
        if part.get_content_type() == "text/html"
    )
    html_payload = html_part.get_payload()
    assert isinstance(html_payload, str)

    assert "&lt;img src=x onerror=&quot;alert(1)&quot;&gt;" in html_payload
    assert "&lt;script&gt;alert(&quot;creator&quot;)&lt;/script&gt;" in html_payload
    assert "<img src=x" not in html_payload
    assert "<script>" not in html_payload
