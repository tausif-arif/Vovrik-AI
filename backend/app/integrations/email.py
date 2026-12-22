"""Transactional email delivery via Resend."""

from __future__ import annotations

import html
import logging

import httpx

from app.errors import ProviderUnavailable

logger = logging.getLogger("app.integrations.email")

RESEND_EMAILS_URL = "https://api.resend.com/emails"


def render_signup_otp_email(*, code: str, recipient_email: str, ttl_minutes: int = 10) -> tuple[str, str, str]:
    """Build a crisp, classic transactional verification email (subject, html, text)."""
    safe_code = html.escape(code.strip())
    safe_email = html.escape(recipient_email.strip())
    subject = f"{safe_code} is your Aqvyn verification code"

    text_body = (
        f"Your Aqvyn verification code is: {code.strip()}\n\n"
        f"Enter this code to verify {recipient_email.strip()} and finish creating your account.\n"
        f"This code expires in {ttl_minutes} minutes.\n\n"
        "If you did not request this code, you can ignore this email."
    )

    html_body = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{subject}</title>
</head>
<body style="margin:0;padding:0;background-color:#f4f4f5;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;color:#18181b;">
  <div style="display:none;max-height:0;overflow:hidden;opacity:0;">Use code {safe_code} to confirm your Aqvyn account. Valid for {ttl_minutes} minutes.</div>
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="background-color:#f4f4f5;padding:40px 16px;">
    <tr>
      <td align="center">
        <table role="presentation" width="100%" cellspacing="0" cellpadding="0" border="0" style="max-width:460px;background-color:#ffffff;border:1px solid #e4e4e7;border-radius:8px;padding:32px;">
          <tr>
            <td style="padding-bottom:24px;">
              <span style="font-size:20px;font-weight:700;letter-spacing:-0.02em;color:#18181b;">Aqvyn</span>
            </td>
          </tr>
          <tr>
            <td style="padding-bottom:12px;">
              <h1 style="margin:0;font-size:18px;font-weight:600;line-height:1.4;color:#18181b;">Verify your email address</h1>
            </td>
          </tr>
          <tr>
            <td style="padding-bottom:24px;font-size:14px;line-height:1.6;color:#52525b;">
              Use the verification code below to confirm <strong style="color:#18181b;font-weight:500;">{safe_email}</strong> and finish setting up your workspace.
            </td>
          </tr>
          <tr>
            <td style="padding-bottom:24px;">
              <div style="background-color:#f4f4f5;border:1px solid #e4e4e7;border-radius:6px;padding:16px 20px;text-align:center;">
                <span style="font-family:'SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace;font-size:28px;font-weight:700;letter-spacing:6px;color:#18181b;">{safe_code}</span>
              </div>
            </td>
          </tr>
          <tr>
            <td style="padding-bottom:24px;font-size:13px;line-height:1.5;color:#71717a;">
              This code expires in {ttl_minutes} minutes. Don&apos;t share it with anyone.
            </td>
          </tr>
          <tr>
            <td style="border-top:1px solid #e4e4e7;padding-top:16px;font-size:12px;line-height:1.5;color:#a1a1aa;">
              If you didn&apos;t try to sign up for Aqvyn, you can safely ignore this message.
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return subject, html_body, text_body


async def send_email(
    *,
    api_key: str | None,
    from_email: str,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str,
) -> None:
    """Send a transactional email through Resend."""
    if not api_key or not api_key.strip():
        raise ProviderUnavailable("Email service is not configured.")

    payload = {
        "from": from_email,
        "to": [to_email],
        "subject": subject,
        "html": html_body,
        "text": text_body,
    }
    headers = {
        "Authorization": f"Bearer {api_key.strip()}",
        "Content-Type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(RESEND_EMAILS_URL, json=payload, headers=headers)
    except httpx.HTTPError as exc:
        logger.warning("resend_request_failed", extra={"error": type(exc).__name__})
        raise ProviderUnavailable("Unable to send verification email right now. Please try again.") from exc

    if response.status_code >= 400:
        detail = ""
        try:
            err_json = response.json()
            detail = str(err_json.get("message") or err_json.get("error") or "")
        except Exception:
            detail = response.text[:200]
        logger.warning(
            "resend_rejected_email",
            extra={"status_code": response.status_code, "detail": detail[:200]},
        )
        if response.status_code in (401, 403, 422):
            raise ProviderUnavailable(
                detail or "Email sender rejected the verification request. Check Resend domain/sender configuration."
            )
        raise ProviderUnavailable("Unable to send verification email right now. Please try again.")
