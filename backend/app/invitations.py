"""Explicit delivery of an existing invitation through authenticated STARTTLS."""

import smtplib
import ssl
from datetime import datetime, timezone
from email.message import EmailMessage

from .errors import ApiError


def send(settings, recipient, name, code, expires):
    deadline = datetime.fromtimestamp(expires, timezone.utc).strftime("%d %b %Y, %H:%M UTC")
    mail = EmailMessage()
    mail["From"] = settings.smtp_sender
    mail["To"] = recipient
    mail["Subject"] = "Your Loreact organization invitation"
    mail.set_content(
        f"You have been invited to join {name} on Loreact.\n\n"
        f"Open {settings.public_base_url}/login.html and log in or sign up using this email. "
        f"Choose Join a team and enter company code {code}.\n\n"
        f"The invitation expires on {deadline}. This code does not verify your email. "
        "If you do not recognize this company, ignore the invitation."
    )
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8) as server:
            server.starttls(context=ssl.create_default_context())
            server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(mail)
    except (OSError, smtplib.SMTPException, UnicodeError) as exc:
        raise ApiError(503, "mail_unavailable", "Delivery could not be confirmed. Check before resending.") from exc
