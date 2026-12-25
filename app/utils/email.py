"""Optional transactional email (Resend or Brevo). Safe no-op when unconfigured."""
import logging
import os

import requests
from flask import current_app

logger = logging.getLogger(__name__)


def _config(name, default=''):
    try:
        value = current_app.config.get(name)
    except RuntimeError:
        value = None
    if value is None:
        value = os.environ.get(name, default)
    return (value or '').strip()


def email_configured():
    return bool((_config('RESEND_API_KEY') or _config('BREVO_API_KEY')) and _config('EMAIL_FROM'))


def send_email(to_email, subject, text, html=None):
    """Send an email via Resend (preferred) or Brevo. Never raises."""
    if not to_email:
        return False
    resend_key = _config('RESEND_API_KEY')
    brevo_key = _config('BREVO_API_KEY')
    sender = _config('EMAIL_FROM', 'SocietyConnect <onboarding@resend.dev>')
    if not resend_key and not brevo_key:
        logger.info("Email not configured; skipping '%s' to %s", subject, to_email)
        return False

    try:
        if resend_key:
            response = requests.post(
                'https://api.resend.com/emails',
                headers={'Authorization': f'Bearer {resend_key}', 'Content-Type': 'application/json'},
                json={
                    'from': sender,
                    'to': [to_email],
                    'subject': subject,
                    'text': text,
                    'html': html or f"<p>{text}</p>",
                },
                timeout=8,
            )
            ok = 200 <= response.status_code < 300
            if not ok:
                logger.warning("Resend email failed (%s): %s", response.status_code, (response.text or '')[:200])
            return ok

        # Brevo transactional API
        if '<' in sender and '>' in sender:
            display_name = sender.split('<')[0].strip().strip('"') or 'SocietyConnect'
            email_addr = sender.split('<')[-1].split('>')[0].strip()
        else:
            display_name = 'SocietyConnect'
            email_addr = sender
        payload = {
            'sender': {'email': email_addr, 'name': display_name},
            'to': [{'email': to_email}],
            'subject': subject,
            'textContent': text,
            'htmlContent': html or f"<p>{text}</p>",
        }
        response = requests.post(
            'https://api.brevo.com/v3/smtp/email',
            headers={'api-key': brevo_key, 'Content-Type': 'application/json'},
            json=payload,
            timeout=8,
        )
        ok = 200 <= response.status_code < 300
        if not ok:
            logger.warning("Brevo email failed (%s): %s", response.status_code, (response.text or '')[:200])
        return ok
    except Exception:
        logger.exception("Email delivery failed for '%s'", subject)
        return False
