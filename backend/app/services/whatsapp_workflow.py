"""End-to-end WhatsApp message processor: triage -> AI extract -> DB pricing -> DRAFT order."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.database import SessionLocal
from app.models import (
    Branch,
    BranchMenuStock,
    DeliveryZone,
    FulfillmentType,
    MenuItem,
    Modifier,
    Order,
    OrderItem,
    OrderSource,
    OrderStatus,
    PaymentStatus,
    WhatsAppLog,
    WhatsAppProcessingStatus,
)
from app.services.ai_extractor import extract_whatsapp_order
from app.services.whatsapp_client import send_whatsapp_text
from app.services.whatsapp_triage import triage_incoming_message
from app.utils.order_codes import generate_unique_order_code


@dataclass
class WorkflowOutcome:
    log: WhatsAppLog
    reply_text: str | None
    draft_order_code: str | None
    checkout_url: str | None


def _build_catalog_context(db: Session) -> dict[str, Any]:
    branches = db.scalars(
        select(Branch)
        .options(selectinload(Branch.delivery_zones))
        .where(Branch.is_active.is_(True))
        .order_by(Branch.name)
    ).all()
    menu_items = db.scalars(select(MenuItem).where(MenuItem.is_active.is_(True))).all()
    modifiers = db.scalars(select(Modifier).where(Modifier.is_active.is_(True))).all()

    return {
        "branches": [
            {
                "id": str(b.id),
                "slug": b.slug,
                "name": b.name,
                "state": b.state,
                "delivery_zones": [
                    {"id": str(z.id), "name": z.name}
                    for z in b.delivery_zones
                    if z.is_active
                ],
            }
            for b in branches
        ],
        "menu_items": [
            {
                "id": str(m.id),
                "name": m.name,
                "category": m.category,
            }
            for m in menu_items
        ],
        "modifiers": [
            {
                "id": str(mod.id),
                "group_name": mod.group_name,
                "name": mod.name,
                "applicable_category": mod.applicable_category,
                "selection_type": mod.selection_type.value,
            }
            for mod in modifiers
        ],
    }


def _create_draft_order_from_extraction(
    db: Session,
    *,
    sender_phone: str,
    wa_user_id: str,
    extraction,
) -> tuple[Order | None, list[str]]:
    """Recalculate all prices from PostgreSQL and persist a DRAFT order (TTL default 2h)."""
    branches = db.scalars(
        select(Branch)
        .options(selectinload(Branch.delivery_zones))
        .where(Branch.is_active.is_(True))
        .order_by(Branch.created_at)
    ).all()
    if not branches:
        return None, ["No active branch found"]

    branch = next(
        (b for b in branches if extraction.branch_guess and b.slug == extraction.branch_guess),
        branches[0],
    )

    # Fetch menu items, stock, and modifiers
    menu_rows = db.scalars(select(MenuItem).where(MenuItem.is_active.is_(True))).all()
    menu_by_id = {str(m.id): m for m in menu_rows}
    menu_by_name = {m.name.lower(): m for m in menu_rows}

    stock_rows = db.scalars(
        select(BranchMenuStock).where(BranchMenuStock.branch_id == branch.id)
    ).all()
    stock_map = {s.menu_item_id: s.is_available for s in stock_rows}

    mod_rows = db.scalars(select(Modifier).where(Modifier.is_active.is_(True))).all()
    mod_by_id = {str(m.id): m for m in mod_rows}
    mod_by_name = {m.name.lower(): m for m in mod_rows}

    order_items: list[OrderItem] = []
    sold_out_items: list[str] = []
    subtotal = Decimal("0.00")

    for ext_item in extraction.items:
        menu_item = (
            menu_by_id.get(ext_item.menu_item_id or "")
            or menu_by_name.get(ext_item.raw_name.lower())
        )
        if menu_item is None:
            continue
        if stock_map.get(menu_item.id, True) is False:
            sold_out_items.append(menu_item.name)
            continue

        mods_json: list[dict[str, Any]] = []
        mods_sum = Decimal("0.00")
        for ext_mod in ext_item.modifiers:
            mod = mod_by_id.get(ext_mod.modifier_id or "") or mod_by_name.get(ext_mod.name.lower())
            if mod is None:
                continue
            if mod.applicable_category and mod.applicable_category != menu_item.category:
                continue
            mod_price = Decimal(mod.price)
            mods_sum += mod_price
            mods_json.append(
                {
                    "id": str(mod.id),
                    "group_name": mod.group_name,
                    "name": mod.name,
                    "price": str(mod_price),
                }
            )

        unit_price = Decimal(menu_item.base_price)
        qty = max(1, min(ext_item.quantity, 200))
        line_total = (unit_price + mods_sum) * qty
        subtotal += line_total
        order_items.append(
            OrderItem(
                menu_item_id=menu_item.id,
                item_name_snapshot=menu_item.name,
                quantity=qty,
                unit_price=unit_price,
                modifiers_json=mods_json,
                special_instructions=ext_item.special_instructions,
                line_total=line_total,
            )
        )

    if not order_items:
        return None, sold_out_items

    fulfillment_type = (
        FulfillmentType.PICKUP
        if (extraction.fulfillment.type or "").lower() == "pickup"
        else FulfillmentType.DELIVERY
    )

    delivery_zone: DeliveryZone | None = None
    delivery_fee = Decimal("0.00")
    if fulfillment_type == FulfillmentType.DELIVERY and extraction.fulfillment.zone_guess:
        guess_lower = extraction.fulfillment.zone_guess.lower()
        for zone in branch.delivery_zones:
            if zone.is_active and (
                zone.name.lower() == guess_lower or guess_lower in zone.name.lower()
            ):
                delivery_zone = zone
                delivery_fee = Decimal(zone.fee)
                break

    expires_at = datetime.now(timezone.utc) + timedelta(minutes=settings.DRAFT_ORDER_TTL_MINUTES)
    order = Order(
        order_code=generate_unique_order_code(db),
        branch_id=branch.id,
        delivery_zone_id=delivery_zone.id if delivery_zone else None,
        delivery_zone_name=delivery_zone.name if delivery_zone else None,
        source=OrderSource.WHATSAPP_AI,
        customer_name=None,
        customer_phone=sender_phone,
        wa_user_id=wa_user_id,
        fulfillment_type=fulfillment_type,
        delivery_address=extraction.fulfillment.address,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total_amount=subtotal + delivery_fee,
        status=OrderStatus.DRAFT,
        payment_status=PaymentStatus.UNPAID,
        expires_at=expires_at,
        items=order_items,
    )
    db.add(order)
    db.flush()
    return order, sold_out_items


def process_whatsapp_log(
    db: Session,
    log: WhatsAppLog,
    *,
    message_type: str = "text",
    send_reply: bool = True,
) -> WorkflowOutcome:
    """Process a persisted WhatsAppLog through triage, optional AI extraction, and draft creation."""
    storefront_url = settings.FRONTEND_BASE_URL.rstrip("/")
    decision = triage_incoming_message(log.raw_message, message_type=message_type)
    log.triage_result = decision.code
    reply_text: str | None = None
    draft_order_code: str | None = None
    checkout_url: str | None = None

    try:
        if decision.code == "IGNORE_GREETING":
            # Cost-aware cooldown: at most 1 welcome link per sender per 12 hours
            cutoff = datetime.now(timezone.utc) - timedelta(hours=12)
            recent_count = db.scalars(
                select(WhatsAppLog.id).where(
                    WhatsAppLog.wa_user_id == log.wa_user_id,
                    WhatsAppLog.id != log.id,
                    WhatsAppLog.created_at >= cutoff,
                )
            ).first()
            if recent_count is None and message_type == "text":
                reply_text = (
                    f"Salam! Welcome to Meenah Shawarma. Order fresh & fast here: {storefront_url} "
                    "or reply with your order (e.g. '2 beef shawarma extra cheese to Tarauni')."
                )
            log.needs_human_review = False
            log.processing_status = WhatsAppProcessingStatus.PROCESSED

        elif decision.code == "RULE_MENU_LINK":
            reply_text = (
                f"View our live menu, prices & delivery zones here: {storefront_url}\n"
                "You can also reply with your items & location and we'll prepare your order link."
            )
            log.needs_human_review = False
            log.processing_status = WhatsAppProcessingStatus.PROCESSED

        elif decision.code == "HUMAN_HANDOFF":
            log.needs_human_review = True
            log.processing_status = WhatsAppProcessingStatus.PROCESSED
            reply_text = (
                "Thanks for reaching out to Meenah Shawarma. A team member has been notified and "
                "will respond to you shortly."
            )

        else:  # FORWARD_TO_AI
            catalog = _build_catalog_context(db)
            extraction = extract_whatsapp_order(log.raw_message, catalog)
            log.parsed_json = extraction.model_dump(mode="json")
            log.confidence_score = extraction.confidence_score

            if extraction.intent == "bulk_catering":
                log.triage_result = "AI_BULK_CATERING"
                log.needs_human_review = True
                reply_text = (
                    "Thank you for contacting Meenah Shawarma Catering! Our branch manager has received "
                    "your bulk/event inquiry and will send your official PDF invoice shortly."
                )
            elif extraction.intent == "complaint":
                log.triage_result = "AI_COMPLAINT_HANDOFF"
                log.needs_human_review = True
                reply_text = (
                    "We're sorry about that! Our manager has been alerted right away and will follow up with you."
                )
            elif extraction.confidence_score >= settings.AI_CONFIDENCE_MEDIUM_THRESHOLD and extraction.items:
                draft_order, sold_out = _create_draft_order_from_extraction(
                    db,
                    sender_phone=log.sender_phone,
                    wa_user_id=log.wa_user_id,
                    extraction=extraction,
                )
                if draft_order is not None:
                    log.linked_order_id = draft_order.id
                    draft_order_code = draft_order.order_code
                    checkout_url = f"{storefront_url}/o/{draft_order.order_code}"
                    is_high = extraction.confidence_score >= settings.AI_CONFIDENCE_HIGH_THRESHOLD
                    log.triage_result = (
                        "AI_DRAFT_HIGH_CONFIDENCE" if is_high else "AI_DRAFT_MEDIUM_CONFIDENCE"
                    )
                    log.needs_human_review = not is_high and bool(sold_out)

                    lines = [
                        f"- {item.quantity}x {item.item_name_snapshot} (NGN {item.line_total:,.0f})"
                        for item in draft_order.items
                    ]
                    sold_note = (
                        f"\nNote: {', '.join(sold_out)} is currently sold out." if sold_out else ""
                    )
                    missing_note = (
                        "\nPlease confirm your name & delivery zone on the link below:"
                        if not draft_order.delivery_zone_id and draft_order.fulfillment_type == FulfillmentType.DELIVERY
                        else "\nTap below to confirm details & upload your transfer receipt:"
                    )
                    reply_text = (
                        f"Your Meenah Shawarma draft order ({draft_order.order_code}) is ready:\n"
                        + "\n".join(lines)
                        + f"\nSubtotal: NGN {draft_order.subtotal:,.0f}"
                        + (
                            f"\nDelivery ({draft_order.delivery_zone_name}): NGN {draft_order.delivery_fee:,.0f}"
                            if draft_order.delivery_zone_name
                            else ""
                        )
                        + f"\nTotal: NGN {draft_order.total_amount:,.0f}"
                        + sold_note
                        + missing_note
                        + f"\n{checkout_url}"
                    )
                else:
                    log.triage_result = "AI_ITEMS_UNAVAILABLE"
                    log.needs_human_review = True
                    sold_txt = f" ({', '.join(sold_out)} currently sold out)" if sold_out else ""
                    reply_text = (
                        f"Some requested items aren't available right now{sold_txt}. "
                        f"Browse live available items here: {storefront_url}"
                    )
            else:
                log.triage_result = "AI_LOW_CONFIDENCE_HANDOFF"
                log.needs_human_review = True
                reply_text = (
                    f"Thanks for messaging Meenah Shawarma! A staff member will assist you shortly, "
                    f"or you can order directly in 30 seconds at {storefront_url}"
                )

            log.processing_status = WhatsAppProcessingStatus.PROCESSED

        db.commit()
        db.refresh(log)

        if send_reply and reply_text:
            send_whatsapp_text(log.sender_phone, reply_text)

        return WorkflowOutcome(
            log=log,
            reply_text=reply_text,
            draft_order_code=draft_order_code,
            checkout_url=checkout_url,
        )
    except Exception:
        log.processing_status = WhatsAppProcessingStatus.FAILED
        log.needs_human_review = True
        db.commit()
        raise


def process_whatsapp_log_background(log_id: UUID, message_type: str = "text") -> None:
    """BackgroundTask entrypoint using its own isolated DB session."""
    with SessionLocal() as db:
        log = db.scalar(select(WhatsAppLog).where(WhatsAppLog.id == log_id))
        if log is None or log.processing_status != WhatsAppProcessingStatus.PENDING:
            return
        process_whatsapp_log(db, log, message_type=message_type, send_reply=True)
