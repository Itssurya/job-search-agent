"""Optional: send email notifications (e.g. when new relevant jobs are found)."""

import logging
import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List

logger = logging.getLogger(__name__)


def send_jobs_email(
    to_email: str,
    subject: str,
    jobs: List[dict],
    smtp_host: str = None,
    smtp_port: int = 587,
    smtp_user: str = None,
    smtp_password: str = None,
    from_email: str = None,
) -> bool:
    smtp_host = smtp_host or os.getenv("SMTP_HOST", "")
    smtp_user = smtp_user or os.getenv("SMTP_USER", "")
    smtp_password = smtp_password or os.getenv("SMTP_PASSWORD", "")
    from_email = from_email or smtp_user or os.getenv("FROM_EMAIL", "noreply@localhost")
    if not smtp_host or not to_email:
        return False

    body_lines = [subject, ""]
    for j in jobs:
        body_lines.append(f"- {j.get('title', 'N/A')} @ {j.get('company', 'N/A')}")
        body_lines.append(f"  {j.get('link', '')}")
        body_lines.append("")

    msg = MIMEMultipart()
    msg["Subject"] = subject
    msg["From"] = from_email
    msg["To"] = to_email
    msg.attach(MIMEText("\n".join(body_lines), "plain"))

    try:
        with smtplib.SMTP(smtp_host, smtp_port) as server:
            if smtp_user and smtp_password:
                server.starttls()
                server.login(smtp_user, smtp_password)
            server.sendmail(from_email, [to_email], msg.as_string())
        return True
    except Exception as e:
        logger.warning("Email send failed: %s", e)
        return False
