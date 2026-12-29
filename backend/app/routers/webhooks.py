import hashlib
import hmac
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.database import get_db
from app.models import WhatsAppLog, WhatsAppProcessingStatus
from app.services.whatsapp_workflow import process_whatsapp_log_background

router = APIRouter(prefix="/api/v1/webhooks", tags=["webhooks"])


def _verify_meta_signature(raw_body: bytes, signature_header: str | None) -> bool:
    secret = (settings.WHATSAPP_APP_SECRET or "").strip()
    if not secret:
        return False
    if not signature_header or not signature_header.startswith("sha256="):
        return False
    expected = "sha256=" + hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_header)


def _extract_message_text(msg: dict[str, Any]) -> tuple[str, str]:
    msg_type = str(msg.get("type") or "text").lower()
    if msg_type == "text":
        return str(msg.get("text", {}).get("body", "")), "text"
    if msg_type == "button":
        return str(msg.get("button", {}).get("text", "")), "text"
    if msg_type == "interactive":
        interactive = msg.get("interactive", {})
        reply = interactive.get("button_reply") or interactive.get("list_reply") or {}
        return str(reply.get("title", "")), "text"
    caption = msg.get(msg_type, {}).get("caption") if isinstance(msg.get(msg_type), dict) else None
    return str(caption or f"[{msg_type} message]"), msg_type


@router.get("/whatsapp", response_class=PlainTextResponse)
def verify_whatsapp_webhook(
    hub_mode: str = Query(default="", alias="hub.mode"),
    hub_verify_token: str = Query(default="", alias="hub.verify_token"),
    hub_challenge: str = Query(default="", alias="hub.challenge"),
) -> PlainTextResponse:
    expected_token = (settings.WHATSAPP_VERIFY_TOKEN or "").strip()
    if (
        hub_mode == "subscribe"
        and expected_token
        and hmac.compare_digest(hub_verify_token, expected_token)
    ):
        return PlainTextResponse(content=hub_challenge, status_code=status.HTTP_200_OK)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Webhook verification failed.")


@router.post("/whatsapp", status_code=status.HTTP_200_OK)
async def ingest_whatsapp_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_hub_signature_256: str | None = Header(default=None, alias="X-Hub-Signature-256"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    raw_body = await request.body()
    if not _verify_meta_signature(raw_body, x_hub_signature_256):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid Meta X-Hub-Signature-256 header.",
        )

    payload = await request.json()
    queued = 0
    deduplicated = 0

    for entry in payload.get("entry", []):
        for change in entry.get("changes", []):
            value = change.get("value", {})
            for msg in value.get("messages", []):
                wamid = str(msg.get("id") or "").strip()
                sender = str(msg.get("from") or "").strip()
                if not wamid or not sender:
                    continue

                # Idempotency check: never process Meta webhook retries twice
                existing = db.scalar(select(WhatsAppLog.id).where(WhatsAppLog.wamid == wamid))
                if existing is not None:
                    deduplicated += 1
                    continue

                raw_text, msg_type = _extract_message_text(msg)
                log = WhatsAppLog(
                    wamid=wamid,
                    sender_phone=sender,
                    wa_user_id=sender,
                    raw_message=raw_text,
                    triage_result="PENDING",
                    processing_status=WhatsAppProcessingStatus.PENDING,
                    needs_human_review=False,
                )
                db.add(log)
                db.flush()
                background_tasks.add_task(process_whatsapp_log_background, log.id, msg_type)
                queued += 1

    db.commit()
    return {"status": "received", "queued": queued, "deduplicated": deduplicated}
