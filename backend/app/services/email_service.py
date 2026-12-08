import asyncio
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import formataddr
from html import escape
import logging
import smtplib
import socket
import ssl
from typing import Literal, Optional
from urllib.parse import urlencode

from app.core.config import Settings, get_settings

logger = logging.getLogger("briefready.email")

ProjectNotificationEvent = Literal[
    "project_created",
    "analysis_completed",
    "brief_generated",
]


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


def validate_smtp_configuration(settings: Optional[Settings] = None) -> tuple[bool, list[str]]:
    """Validate active SMTP settings without exposing credentials or tokens."""
    current = settings or get_settings()
    errors = current.validate_smtp_settings()
    return (len(errors) == 0, errors)


def log_startup_email_status(settings: Optional[Settings] = None) -> None:
    """Log safe startup diagnostics for the configured email provider."""
    current = settings or get_settings()
    provider = current.EMAIL_PROVIDER.strip().lower()
    if provider != "smtp":
        logger.info("Email service initialized (provider=%s).", provider)
        return

    ok, errors = validate_smtp_configuration(current)
    host = (current.SMTP_HOST or "").strip() or "<unset>"
    if ok:
        logger.info(
            "Email service initialized for SMTP (host=%s, port=%s, starttls=%s).",
            host,
            current.SMTP_PORT,
            current.effective_smtp_starttls,
        )
    else:
        logger.warning(
            "SMTP email provider enabled with incomplete configuration (%s).",
            "; ".join(errors),
        )


def _render_branded_email(
    *,
    eyebrow: str,
    title: str,
    greeting_name: str,
    paragraphs: list[str],
    cta_label: Optional[str] = None,
    cta_url: Optional[str] = None,
    highlights: Optional[list[str]] = None,
    footer_note: str = "",
) -> str:
    safe_eyebrow = escape(eyebrow)
    safe_title = escape(title)
    safe_greeting = escape(greeting_name or "there")
    safe_footer = escape(
        footer_note
        or "Sent by BriefReady — AI-powered requirement clarity & project brief workspace."
    )

    para_html = "".join(
        f'<p style="margin:0 0 14px;font-size:15px;line-height:1.6;color:#2A1F3D;">{escape(p)}</p>'
        for p in paragraphs
        if p.strip()
    )

    highlights_html = ""
    if highlights:
        items_html = "".join(
            f'<li style="margin:0 0 8px;font-size:14px;line-height:1.5;color:#2A1F3D;">{escape(item)}</li>'
            for item in highlights
            if item.strip()
        )
        if items_html:
            highlights_html = (
                '<div style="margin:18px 0;padding:16px 18px;border-radius:14px;'
                'background-color:#F5F3FF;border:1px solid #DDD6FE;">'
                f'<ul style="margin:0;padding-left:18px;">{items_html}</ul>'
                "</div>"
            )

    cta_html = ""
    fallback_link_html = ""
    if cta_label and cta_url:
        safe_cta = escape(cta_label)
        safe_url = escape(cta_url)
        cta_html = (
            '<div style="margin:24px 0 18px;">'
            f'<a href="{safe_url}" '
            'style="display:inline-block;padding:13px 26px;border-radius:9999px;'
            "background-color:#6D28D9;color:#FFFFFF;font-size:14px;font-weight:700;"
            'text-decoration:none;letter-spacing:0.01em;">'
            f"{safe_cta}"
            "</a>"
            "</div>"
        )
        fallback_link_html = (
            '<p style="margin:12px 0 0;font-size:12px;line-height:1.5;color:#6B5B84;word-break:break-all;">'
            f"If the button above does not open, copy and paste this URL into your browser:<br />"
            f'<a href="{safe_url}" style="color:#6D28D9;text-decoration:underline;">{safe_url}</a>'
            "</p>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>{safe_title}</title>
  </head>
  <body style="margin:0;padding:0;background-color:#F4F1FA;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#160B2C;">
    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background-color:#F4F1FA;padding:28px 12px;">
      <tr>
        <td align="center">
          <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;background-color:#FFFFFF;border-radius:20px;overflow:hidden;border:1px solid #E9E2F5;box-shadow:0 16px 36px -24px rgba(22,11,44,0.35);">
            <tr>
              <td style="background:linear-gradient(135deg,#160B2C 0%,#3B1678 100%);padding:26px 30px;">
                <table role="presentation" width="100%" cellspacing="0" cellpadding="0">
                  <tr>
                    <td>
                      <span style="display:inline-block;font-size:20px;font-weight:800;letter-spacing:-0.02em;color:#FFFFFF;">
                        Brief<span style="color:#C4F135;">Ready</span>
                      </span>
                    </td>
                    <td align="right">
                      <span style="display:inline-block;padding:4px 12px;border-radius:9999px;background-color:rgba(255,255,255,0.12);color:#C4F135;font-size:11px;font-weight:700;letter-spacing:0.08em;text-transform:uppercase;">
                        {safe_eyebrow}
                      </span>
                    </td>
                  </tr>
                </table>
                <h1 style="margin:18px 0 0;font-size:22px;line-height:1.28;font-weight:700;color:#FFFFFF;">
                  {safe_title}
                </h1>
              </td>
            </tr>
            <tr>
              <td style="padding:28px 30px 24px;">
                <p style="margin:0 0 14px;font-size:15px;font-weight:600;color:#160B2C;">
                  Hi {safe_greeting},
                </p>
                {para_html}
                {highlights_html}
                {cta_html}
                {fallback_link_html}
              </td>
            </tr>
            <tr>
              <td style="padding:18px 30px;background-color:#FAF8FD;border-top:1px solid #EFEAF8;">
                <p style="margin:0;font-size:12px;line-height:1.5;color:#6B5B84;">
                  {safe_footer}
                </p>
              </td>
            </tr>
          </table>
        </td>
      </tr>
    </table>
  </body>
</html>"""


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
        ok, config_errors = validate_smtp_configuration(settings)
        if not ok:
            logger.error(
                "SMTP configuration invalid; cannot deliver email (template=%s, errors=%s).",
                msg.template,
                "; ".join(config_errors),
            )
            return False

        mime = EmailMessage()
        mime["Subject"] = msg.subject
        mime["From"] = formataddr(
            (settings.effective_smtp_from_name, settings.effective_smtp_from_email)
        )
        mime["To"] = msg.to_email
        mime.set_content(msg.text_body)
        mime.add_alternative(msg.html_body, subtype="html")

        try:
            with smtplib.SMTP(
                settings.SMTP_HOST.strip(),
                int(settings.SMTP_PORT),
                timeout=int(settings.SMTP_TIMEOUT_SECONDS),
            ) as server:
                server.ehlo()
                if settings.effective_smtp_starttls:
                    server.starttls(context=ssl.create_default_context())
                    server.ehlo()
                if settings.SMTP_USERNAME.strip():
                    server.login(settings.SMTP_USERNAME.strip(), settings.SMTP_PASSWORD)
                server.send_message(mime)
            logger.info("Email delivered via SMTP (template=%s).", msg.template)
            return True
        except smtplib.SMTPAuthenticationError:
            logger.error(
                "SMTP authentication failed while sending template=%s; verify SMTP_USERNAME and Google App Password.",
                msg.template,
            )
            return False
        except (TimeoutError, socket.timeout):
            logger.error(
                "SMTP connection timed out after %ss while sending template=%s.",
                settings.SMTP_TIMEOUT_SECONDS,
                msg.template,
            )
            return False
        except Exception as exc:
            logger.error(
                "SMTP email delivery failed (template=%s, error=%s).",
                msg.template,
                type(exc).__name__,
            )
            return False

    logger.warning("Unsupported EMAIL_PROVIDER '%s' (template=%s).", provider, msg.template)
    return False


def send_welcome_email(
    to_email: str,
    full_name: str,
    *,
    role: str = "Freelancer",
    workspace_name: str = "",
) -> bool:
    settings = get_settings()
    base = settings.effective_frontend_base_url
    portal_path = "/client/dashboard" if role.strip().lower() == "client" else "/freelancer/dashboard"
    dashboard_url = f"{base}{portal_path}"

    subject = "Welcome to BriefReady"
    workspace_note = f" in your workspace '{workspace_name}'" if workspace_name.strip() else ""
    intro = (
        f"Welcome to BriefReady{workspace_note}! BriefReady helps freelancers and client teams turn "
        "unstructured notes, emails, and uploaded specification files into confirmed, evidence-backed "
        "requirements, clear clarification workflows, and polished 16-section project briefs."
    )
    highlights = [
        "Upload PDF, DOCX, TXT, CSV, JSON, Markdown, or Excel scope documents.",
        "Review AI-extracted requirements alongside evidence, ambiguities, and quality scores.",
        "Collaborate on open clarification questions and export structured project briefs.",
    ]
    text_body = (
        f"Hi {full_name or 'there'},\n\n"
        f"{intro}\n\n"
        "What you can do next:\n"
        + "\n".join(f"- {item}" for item in highlights)
        + f"\n\nOpen your workspace: {dashboard_url}\n"
    )
    html_body = _render_branded_email(
        eyebrow="Welcome",
        title="Welcome to BriefReady",
        greeting_name=full_name,
        paragraphs=[intro],
        highlights=highlights,
        cta_label="Open Your Workspace",
        cta_url=dashboard_url,
        footer_note="Need help getting started? Sign in anytime to create your first project brief.",
    )
    return _send_email_message(
        OutboxEmail(
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            template="welcome",
        )
    )


def send_verification_email(to_email: str, full_name: str, raw_token: str) -> bool:
    settings = get_settings()
    base = settings.effective_frontend_base_url
    verify_url = f"{base}/verify-email?{urlencode({'token': raw_token})}"
    ttl = settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_MINUTES

    subject = "Verify your BriefReady email address"
    text_body = (
        f"Hi {full_name or 'there'},\n\n"
        f"Please verify your email address for BriefReady by visiting:\n{verify_url}\n\n"
        f"This link expires in {ttl} minutes and can only be used once.\n"
        "If you did not create a BriefReady account, you can safely ignore this email.\n"
    )
    html_body = _render_branded_email(
        eyebrow="Email Verification",
        title="Confirm your email address",
        greeting_name=full_name,
        paragraphs=[
            "Thanks for joining BriefReady. Click the button below to verify your email address and activate full account notifications.",
            f"For your security, this single-use verification link expires in {ttl} minutes.",
        ],
        cta_label="Verify Email Address",
        cta_url=verify_url,
        footer_note="If you did not create a BriefReady account, you can safely ignore this email.",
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
    base = settings.effective_frontend_base_url
    reset_url = f"{base}/reset-password?{urlencode({'token': raw_token})}"
    ttl = settings.PASSWORD_RESET_TOKEN_EXPIRE_MINUTES

    subject = "Reset your BriefReady password"
    text_body = (
        f"Hi {full_name or 'there'},\n\n"
        f"We received a request to reset your BriefReady password.\n"
        f"Open this link to choose a new password:\n{reset_url}\n\n"
        f"This link expires in {ttl} minutes and can only be used once.\n"
        "If you did not request a password reset, you can safely ignore this email.\n"
    )
    html_body = _render_branded_email(
        eyebrow="Password Reset",
        title="Reset your password",
        greeting_name=full_name,
        paragraphs=[
            "We received a request to reset your BriefReady password.",
            f"This secure single-use link expires in {ttl} minutes.",
        ],
        cta_label="Choose a New Password",
        cta_url=reset_url,
        footer_note="If you did not request a password reset, no changes have been made and you can safely ignore this message.",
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


def send_project_notification_email(
    to_email: str,
    full_name: str,
    *,
    event_type: ProjectNotificationEvent,
    project_name: str,
    project_id: int,
    role: str = "Freelancer",
    summary: str = "",
    highlights: Optional[list[str]] = None,
) -> bool:
    settings = get_settings()
    base = settings.effective_frontend_base_url
    portal_path = "/client/dashboard" if role.strip().lower() == "client" else "/freelancer/dashboard"
    project_url = f"{base}{portal_path}?{urlencode({'project': str(project_id)})}"

    meta = {
        "project_created": (
            f"Project created: {project_name}",
            "Project Created",
            f"Your new BriefReady project \"{project_name}\" is ready for client notes, uploaded specs, and AI requirement extraction.",
        ),
        "analysis_completed": (
            f"Requirement analysis ready: {project_name}",
            "Analysis Complete",
            f"Requirement extraction finished for \"{project_name}\". Review confirmed items, unclear phrases, and quality scores in your workspace.",
        ),
        "brief_generated": (
            f"Project brief generated: {project_name}",
            "Brief Ready",
            f"A structured project brief has been generated for \"{project_name}\" and saved to your workspace.",
        ),
    }[event_type]

    subject, eyebrow, lead = meta
    paragraphs = [lead]
    if summary.strip():
        paragraphs.append(summary.strip())

    text_highlights = (
        "\nHighlights:\n" + "\n".join(f"- {item}" for item in highlights) + "\n"
        if highlights
        else ""
    )
    text_body = (
        f"Hi {full_name or 'there'},\n\n"
        f"{lead}\n"
        + (f"{summary.strip()}\n" if summary.strip() else "")
        + f"{text_highlights}\n"
        f"View in BriefReady: {project_url}\n"
    )
    html_body = _render_branded_email(
        eyebrow=eyebrow,
        title=subject,
        greeting_name=full_name,
        paragraphs=paragraphs,
        highlights=highlights,
        cta_label="Open Project Workspace",
        cta_url=project_url,
        footer_note="You received this workspace update because you are a member or owner of this BriefReady project.",
    )
    return _send_email_message(
        OutboxEmail(
            to_email=to_email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
            template="project_notification",
        )
    )


def send_security_notification_email(to_email: str, full_name: str, action_summary: str) -> bool:
    settings = get_settings()
    base = settings.effective_frontend_base_url
    subject = "BriefReady security notification"
    text_body = (
        f"Hi {full_name or 'there'},\n\n"
        f"This is a confirmation that the following security action occurred on your BriefReady account:\n"
        f"{action_summary}\n\n"
        "All previously active sessions have been signed out. If this was not you, reset your password immediately.\n"
    )
    html_body = _render_branded_email(
        eyebrow="Security Alert",
        title="Security activity on your account",
        greeting_name=full_name,
        paragraphs=[
            "This is a confirmation that the following security action occurred on your BriefReady account:",
            action_summary,
            "All previously active sessions have been signed out. If this was not you, reset your password immediately.",
        ],
        cta_label="Reset Password",
        cta_url=f"{base}/forgot-password",
        footer_note="This automated security notice cannot be disabled.",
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


async def send_welcome_email_async(
    to_email: str,
    full_name: str,
    *,
    role: str = "Freelancer",
    workspace_name: str = "",
) -> bool:
    return await asyncio.to_thread(
        send_welcome_email,
        to_email,
        full_name,
        role=role,
        workspace_name=workspace_name,
    )


async def send_verification_email_async(to_email: str, full_name: str, raw_token: str) -> bool:
    return await asyncio.to_thread(send_verification_email, to_email, full_name, raw_token)


async def send_password_reset_email_async(to_email: str, full_name: str, raw_token: str) -> bool:
    return await asyncio.to_thread(send_password_reset_email, to_email, full_name, raw_token)


async def send_project_notification_email_async(
    to_email: str,
    full_name: str,
    *,
    event_type: ProjectNotificationEvent,
    project_name: str,
    project_id: int,
    role: str = "Freelancer",
    summary: str = "",
    highlights: Optional[list[str]] = None,
) -> bool:
    return await asyncio.to_thread(
        send_project_notification_email,
        to_email,
        full_name,
        event_type=event_type,
        project_name=project_name,
        project_id=project_id,
        role=role,
        summary=summary,
        highlights=highlights,
    )


async def send_security_notification_email_async(
    to_email: str, full_name: str, action_summary: str
) -> bool:
    return await asyncio.to_thread(
        send_security_notification_email, to_email, full_name, action_summary
    )
