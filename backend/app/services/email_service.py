import asyncio
from dataclasses import dataclass
from email.message import EmailMessage
from html import escape
import logging
import smtplib
from urllib.parse import urlencode

from app.core.config import get_settings

logger = logging.getLogger("briefready.email")


@dataclass
class OutboxEmail:
    to_email: str
    subject: str
    text_body: str
    html_body: str
    template: str


# In-memory test/dev outbox (never logged raw; inspectable in automated tests).
_DEV_OUTBOX: list[OutboxEmail] = []


def get_dev_outbox() -> list[OutboxEmail]:
    return list(_DEV_OUTBOX)


def clear_dev_outbox() -> None:
    _DEV_OUTBOX.clear()


def _send_email_message(msg: OutboxEmail) -> bool:
    settings = get_settings()
    provider = settings.EMAIL_PROVIDER.strip().lower()

    if provider == "disabled":
        logger.info("Email delivery disabled (template=%s).", msg.template)
        return False

    if provider == "console" or settings.ENVIRONMENT.strip().lower() == "test":
        _DEV_OUTBOX.append(msg)
        if len(_DEV_OUTBOX) > 200:
            del _DEV_OUTBOX[:-200]
        logger.info("Email queued in %s outbox (template=%s).", provider, msg.template)
        return True

    if provider == "smtp":
        if not settings.SMTP_HOST.strip():
            logger.error("SMTP_HOST is not configured; cannot deliver email (template=%s).", msg.template)
            return False

        mime = EmailMessage()
        mime["Subject"] = msg.subject
        mime["From"] = f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM_ADDRESS}>"
        mime["To"] = msg.to_email
        mime.set_content(msg.text_body)
        mime.add_alternative(msg.html_body, subtype="html")

        try:
            with smtplib.SMTP(settings.SMTP_HOST.strip(), settings.SMTP_PORT, timeout=15) as server:
                if settings.SMTP_USE_TLS:
                    server.starttls()
                if settings.SMTP_USERNAME.strip():
                    server.login(settings.SMTP_USERNAME.strip(), settings.SMTP_PASSWORD)
                server.send_message(mime)
            logger.info("Email delivered via SMTP (template=%s).", msg.template)
            return True
        except Exception as exc:
            logger.error(
                "SMTP email delivery failed (template=%s, error=%s).",
                msg.template,
                type(exc).__name__,
            )
            return False

    logger.warning("Unsupported EMAIL_PROVIDER '%s' (template=%s).", provider, msg.template)
    return False


def send_verification_email(to_email: str, full_name: str, raw_token: str) -> bool:
    settings = get_settings()
    base = settings.FRONTEND_APP_URL.rstrip("/")
    verify_url = f"{base}/verify-email?{urlencode({'token': raw_token})}"
    safe_name = escape(full_name or "there")
    safe_url = escape(verify_url)

    subject = "Verify your BriefReady email address"
    text_body = (
        f"Hi {full_name or 'there'},\n\n"
        f"Please verify your email address for BriefReady by visiting:\n{verify_url}\n\n"
        f"This link expires in {settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES} minutes.\n"
        "If you did not create a BriefReady account, you can safely ignore this email.\n"
    )
    html_body = (
        f"<p>Hi {safe_name},</p>"
        "<p>Please verify your email address for <strong>BriefReady</strong>:</p>"
        f'<p><a href="{safe_url}">Verify Email Address</a></p>'
        f"<p>This link expires in {settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES} minutes.</p>"
        "<p>If you did not create a BriefReady account, you can safely ignore this message.</p>"
    )
    return _send_email_message(
        OutboxEmail(
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            template="email_verification",
        )
    )


def send_password_reset_email(to_email: str, full_name: str, raw_token: str) -> bool:
    settings = get_settings()
    base = settings.FRONTEND_APP_URL.rstrip("/")
    reset_url = f"{base}/reset-password?{urlencode({'token': raw_token})}"
    safe_name = escape(full_name or "there")
    safe_url = escape(reset_url)

    subject = "Reset your BriefReady password"
    text_body = (
        f"Hi {full_name or 'there'},\n\n"
        f"We received a request to reset your BriefReady password.\n"
        f"Open this link to choose a new password:\n{reset_url}\n\n"
        f"This link expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes and can only be used once.\n"
        "If you did not request a password reset, you can safely ignore this email.\n"
    )
    html_body = (
        f"<p>Hi {safe_name},</p>"
        "<p>We received a request to reset your <strong>BriefReady</strong> password.</p>"
        f'<p><a href="{safe_url}">Reset Password</a></p>'
        f"<p>This link expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES} minutes and can only be used once.</p>"
        "<p>If you did not request a password reset, you can safely ignore this message.</p>"
    )
    return _send_email_message(
        OutboxEmail(
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            template="password_reset",
        )
    )


def send_security_notification_email(to_email: str, full_name: str, action_summary: str) -> bool:
    safe_name = escape(full_name or "there")
    safe_action = escape(action_summary)
    subject = "BriefReady security notification"
    text_body = (
        f"Hi {full_name or 'there'},\n\n"
        f"This is a confirmation that the following security action occurred on your BriefReady account:\n"
        f"{action_summary}\n\n"
        "All previously active sessions have been signed out. If this was not you, reset your password immediately.\n"
    )
    html_body = (
        f"<p>Hi {safe_name},</p>"
        "<p>This is a confirmation that the following security action occurred on your <strong>BriefReady</strong> account:</p>"
        f"<p><strong>{safe_action}</strong></p>"
        "<p>All previously active sessions have been signed out. If this was not you, reset your password immediately.</p>"
    )
    return _send_email_message(
        OutboxEmail(
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            template="security_notification",
        )
    )


async def send_verification_email_async(to_email: str, full_name: str, raw_token: str) -> bool:
    return await asyncio.to_thread(send_verification_email, to_email, full_name, raw_token)


async def send_password_reset_email_async(to_email: str, full_name: str, raw_token: str) -> bool:
    return await asyncio.to_thread(send_password_reset_email, to_email, full_name, raw_token)


async def send_security_notification_email_async(
    to_email: str, full_name: str, action_summary: str
) -> bool:
    return await asyncio.to_thread(
        send_security_notification_email, to_email, full_name, action_summary
    )
