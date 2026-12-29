"""Meta WhatsApp Cloud API outbound text message client."""

import logging

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)


def _has_meta_credentials() -> bool:
    token = (settings.WHATSAPP_ACCESS_TOKEN or "").strip()
    phone_id = (settings.WHATSAPP_PHONE_NUMBER_ID or "").strip()
    return (
        bool(token)
        and bool(phone_id)
        and not token.startswith("replace-")
        and not phone_id.startswith("your-")
    )


def send_whatsapp_text(recipient_phone: str, body: str) -> bool:
    """Send a reply via Meta WhatsApp Cloud API if configured; otherwise log cleanly."""
    if not body:
        return False
    if not _has_meta_credentials():
        logger.info("[WhatsApp Dev Stub] To=%s | Body=%s", recipient_phone, body)
        return False

    url = f"https://graph.facebook.com/v22.0/{settings.WHATSAPP_PHONE_NUMBER_ID}/messages"
    headers = {
        "Authorization": f"Bearer {settings.WHATSAPP_ACCESS_TOKEN}",
        "Content-Type": "application/json",
    }
    payload = {
        "messaging_product": "whatsapp",
        "to": recipient_phone,
        "type": "text",
        "text": {"preview_url": True, "body": body},
    }
    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            return True
    except Exception as exc:
        logger.warning("Failed to deliver WhatsApp reply to %s: %s", recipient_phone, exc)
        return False
