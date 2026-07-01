"""
Email service — sends parent invite emails via SMTP.
If SMTP is not configured, logs the invite to stdout instead.
"""

from __future__ import annotations
import smtplib
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from app.config import get_settings

logger = logging.getLogger(__name__)


def send_parent_invite(
    parent_email: str,
    student_name: str,
    student_code: str,
    teacher_name: str = "Your child's teacher",
) -> bool:
    """
    Sends an invite email to the parent.
    Returns True if sent, False if SMTP not configured (logs instead).
    """
    settings = get_settings()

    subject = f"EduTrace — Access {student_name}'s learning progress"
    body = f"""Hi,

{teacher_name} has added {student_name} to EduTrace, an AI-powered learning diagnostics platform.

To access {student_name}'s weekly progress reports:

  1. Go to {settings.app_url}
  2. Click "Register" and choose "Parent"
  3. Enter your invite code: {student_code}

This code is unique to {student_name}. Once you register, you'll be permanently linked to their progress.

Best regards,
EduTrace
"""

    if not settings.smtp_host or not settings.smtp_user:
        logger.info(
            "[EMAIL NOT CONFIGURED] Would send to %s | student: %s | code: %s",
            parent_email, student_name, student_code,
        )
        print(f"\n📧 INVITE (not sent — SMTP not configured):\n  To: {parent_email}\n  Student: {student_name}\n  Code: {student_code}\n")
        return False

    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from or settings.smtp_user
        msg["To"] = parent_email
        msg.attach(MIMEText(body, "plain"))

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            server.ehlo()
            server.starttls()
            server.login(settings.smtp_user, settings.smtp_password)
            server.sendmail(msg["From"], [parent_email], msg.as_string())

        logger.info("Invite sent to %s for student %s", parent_email, student_name)
        return True
    except Exception as e:
        logger.error("Failed to send invite to %s: %s", parent_email, e)
        return False
