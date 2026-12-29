from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import require_roles
from app.models import (
    AuditLog,
    Order,
    User,
    UserRole,
    WhatsAppLog,
    WhatsAppProcessingStatus,
)
from app.schemas.whatsapp import (
    WhatsAppLogOut,
    WhatsAppSimulateRequest,
    WhatsAppSimulateResponse,
)
from app.services.whatsapp_workflow import process_whatsapp_log

router = APIRouter(prefix="/api/v1/admin/whatsapp", tags=["admin-whatsapp"])


def _serialize_logs(db: Session, logs: list[WhatsAppLog]) -> list[WhatsAppLogOut]:
    order_ids = [log.linked_order_id for log in logs if log.linked_order_id]
    order_code_map: dict[UUID, str] = {}
    if order_ids:
        rows = db.execute(select(Order.id, Order.order_code).where(Order.id.in_(order_ids))).all()
        order_code_map = {oid: code for oid, code in rows}

    results: list[WhatsAppLogOut] = []
    for log in logs:
        out = WhatsAppLogOut.model_validate(log)
        out.linked_order_code = (
            order_code_map.get(log.linked_order_id) if log.linked_order_id else None
        )
        results.append(out)
    return results


@router.get("/review", response_model=list[WhatsAppLogOut])
def list_whatsapp_review_logs(
    needs_human_review: bool | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> list[WhatsAppLogOut]:
    query = select(WhatsAppLog).order_by(WhatsAppLog.created_at.desc()).limit(limit)
    if needs_human_review is not None:
        query = query.where(WhatsAppLog.needs_human_review.is_(needs_human_review))
    logs = db.scalars(query).all()
    return _serialize_logs(db, logs)


@router.patch("/logs/{log_id}/resolve", response_model=WhatsAppLogOut)
def resolve_whatsapp_review_log(
    log_id: UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> WhatsAppLogOut:
    log = db.scalar(select(WhatsAppLog).where(WhatsAppLog.id == log_id))
    if log is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="WhatsApp log not found.")

    log.needs_human_review = False
    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=current_user.branch_id,
            action="whatsapp_review_resolved",
            entity_type="whatsapp_log",
            entity_id=str(log.id),
            metadata_json={"wamid": log.wamid, "triage_result": log.triage_result},
        )
    )
    db.commit()
    db.refresh(log)
    return _serialize_logs(db, [log])[0]


@router.post("/simulate", response_model=WhatsAppSimulateResponse)
def simulate_whatsapp_intake(
    payload: WhatsAppSimulateRequest,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> WhatsAppSimulateResponse:
    """Run a test message through the real triage + AI extraction + DB draft pipeline."""
    log = WhatsAppLog(
        wamid=f"sim-{uuid4().hex}",
        sender_phone=payload.sender_phone.strip(),
        wa_user_id=payload.sender_phone.strip(),
        raw_message=payload.message.strip(),
        triage_result="PENDING",
        processing_status=WhatsAppProcessingStatus.PENDING,
        needs_human_review=False,
    )
    db.add(log)
    db.flush()

    outcome = process_whatsapp_log(
        db,
        log,
        message_type=payload.message_type,
        send_reply=False,
    )
    serialized_log = _serialize_logs(db, [outcome.log])[0]
    return WhatsAppSimulateResponse(
        log=serialized_log,
        reply_text=outcome.reply_text,
        draft_order_code=outcome.draft_order_code,
        checkout_url=outcome.checkout_url,
    )
