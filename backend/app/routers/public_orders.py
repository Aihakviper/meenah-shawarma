from datetime import datetime, timezone

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.models import (
    Branch,
    BranchMenuStock,
    DeliveryZone,
    MenuItem,
    Modifier,
    Order,
    OrderItem,
    OrderSource,
    OrderStatus,
    PaymentStatus,
)
from app.schemas.orders import (
    BranchMenuResponse,
    BranchPublic,
    DeliveryZonePublic,
    DraftOrderConfirm,
    MenuItemWithStock,
    ModifierPublic,
    OrderItemOut,
    OrderPublicOut,
    PublicOrderCreate,
)
from app.services.order_pricing import calculate_order_pricing
from app.utils.order_codes import generate_unique_order_code, mask_phone
from app.utils.storage import resolve_storage_url, save_receipt_file

router = APIRouter(prefix="/api/v1", tags=["public"])


def _serialize_branch(branch: Branch) -> BranchPublic:
    active_zones = [
        DeliveryZonePublic.model_validate(z)
        for z in sorted(branch.delivery_zones, key=lambda item: (item.fee, item.name))
        if z.is_active
    ]
    return BranchPublic(
        id=branch.id,
        name=branch.name,
        state=branch.state,
        slug=branch.slug,
        address=branch.address,
        phone=branch.phone,
        bank_name=branch.bank_name,
        account_number=branch.account_number,
        account_name=branch.account_name,
        opening_hours_json=branch.opening_hours_json,
        delivery_zones=active_zones,
    )


def _serialize_public_order(order: Order) -> OrderPublicOut:
    return OrderPublicOut(
        id=order.id,
        order_code=order.order_code,
        branch_id=order.branch_id,
        source=order.source,
        customer_name=order.customer_name,
        customer_phone_masked=mask_phone(order.customer_phone),
        fulfillment_type=order.fulfillment_type,
        delivery_zone_name=order.delivery_zone_name,
        delivery_address=order.delivery_address,
        subtotal=order.subtotal,
        delivery_fee=order.delivery_fee,
        total_amount=order.total_amount,
        status=order.status,
        payment_status=order.payment_status,
        receipt_url=resolve_storage_url(order.receipt_url),
        rejection_reason=order.rejection_reason,
        expires_at=order.expires_at,
        created_at=order.created_at,
        bank_name=order.branch.bank_name,
        account_number=order.branch.account_number,
        account_name=order.branch.account_name,
        items=[OrderItemOut.model_validate(item) for item in order.items],
    )


@router.get("/branches", response_model=list[BranchPublic])
def list_branches(db: Session = Depends(get_db)) -> list[BranchPublic]:
    branches = db.scalars(
        select(Branch)
        .options(selectinload(Branch.delivery_zones))
        .where(Branch.is_active.is_(True))
        .order_by(Branch.name)
    ).all()
    return [_serialize_branch(b) for b in branches]


@router.get("/branches/{slug}/menu", response_model=BranchMenuResponse)
def get_branch_menu(slug: str, db: Session = Depends(get_db)) -> BranchMenuResponse:
    branch = db.scalar(
        select(Branch)
        .options(selectinload(Branch.delivery_zones))
        .where(Branch.slug == slug, Branch.is_active.is_(True))
    )
    if branch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found.")

    menu_items = db.scalars(
        select(MenuItem)
        .where(MenuItem.is_active.is_(True))
        .order_by(MenuItem.category, MenuItem.name)
    ).all()
    stock_rows = db.scalars(
        select(BranchMenuStock).where(BranchMenuStock.branch_id == branch.id)
    ).all()
    stock_map = {s.menu_item_id: s.is_available for s in stock_rows}

    modifiers = db.scalars(
        select(Modifier)
        .where(Modifier.is_active.is_(True))
        .order_by(Modifier.group_name, Modifier.price, Modifier.name)
    ).all()

    categories = list(dict.fromkeys(item.category for item in menu_items))
    items_with_stock = [
        MenuItemWithStock(
            id=item.id,
            category=item.category,
            name=item.name,
            description=item.description,
            base_price=item.base_price,
            image_url=item.image_url,
            is_available=stock_map.get(item.id, True),
        )
        for item in menu_items
    ]

    return BranchMenuResponse(
        branch=_serialize_branch(branch),
        categories=categories,
        items=items_with_stock,
        modifiers=[ModifierPublic.model_validate(m) for m in modifiers],
    )


@router.post("/orders", response_model=OrderPublicOut, status_code=status.HTTP_201_CREATED)
def create_public_order(
    payload: PublicOrderCreate, db: Session = Depends(get_db)
) -> OrderPublicOut:
    pricing = calculate_order_pricing(
        db,
        branch_id=payload.branch_id,
        fulfillment_type=payload.fulfillment_type,
        delivery_zone_id=payload.delivery_zone_id,
        delivery_address=payload.delivery_address,
        requested_items=payload.items,
    )

    order = Order(
        order_code=generate_unique_order_code(db),
        branch_id=pricing.branch.id,
        delivery_zone_id=pricing.delivery_zone.id if pricing.delivery_zone else None,
        delivery_zone_name=pricing.delivery_zone.name if pricing.delivery_zone else None,
        source=OrderSource.WEB,
        customer_name=payload.customer_name.strip(),
        customer_phone=payload.customer_phone.strip(),
        fulfillment_type=payload.fulfillment_type,
        delivery_address=(
            payload.delivery_address.strip() if payload.delivery_address else None
        ),
        subtotal=pricing.subtotal,
        delivery_fee=pricing.delivery_fee,
        total_amount=pricing.total_amount,
        status=OrderStatus.AWAITING_TRANSFER,
        payment_status=PaymentStatus.UNPAID,
    )
    order.items = [
        OrderItem(
            menu_item_id=line.menu_item_id,
            item_name_snapshot=line.item_name_snapshot,
            quantity=line.quantity,
            unit_price=line.unit_price,
            modifiers_json=line.modifiers_json,
            special_instructions=line.special_instructions,
            line_total=line.line_total,
        )
        for line in pricing.items
    ]
    db.add(order)
    db.commit()

    loaded = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.branch))
        .where(Order.id == order.id)
    )
    return _serialize_public_order(loaded)


@router.get("/orders/{order_code}", response_model=OrderPublicOut)
def get_public_order(order_code: str, db: Session = Depends(get_db)) -> OrderPublicOut:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.branch))
        .where(Order.order_code == order_code.upper())
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    return _serialize_public_order(order)


@router.patch("/orders/{order_code}/confirm", response_model=OrderPublicOut)
def confirm_draft_order(
    order_code: str, payload: DraftOrderConfirm, db: Session = Depends(get_db)
) -> OrderPublicOut:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.branch))
        .where(Order.order_code == order_code.upper())
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status != OrderStatus.DRAFT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only DRAFT orders can be confirmed.",
        )
    if order.expires_at:
        expires_utc = (
            order.expires_at
            if order.expires_at.tzinfo is not None
            else order.expires_at.replace(tzinfo=timezone.utc)
        )
        if expires_utc < datetime.now(timezone.utc):
            order.status = OrderStatus.EXPIRED
            db.commit()
            raise HTTPException(
                status_code=status.HTTP_410_GONE,
                detail="This draft order link has expired. Please place a new order.",
            )

    if payload.items is not None:
        pricing = calculate_order_pricing(
            db,
            branch_id=order.branch_id,
            fulfillment_type=payload.fulfillment_type,
            delivery_zone_id=payload.delivery_zone_id,
            delivery_address=payload.delivery_address,
            requested_items=payload.items,
        )
        order.items.clear()
        for line in pricing.items:
            order.items.append(
                OrderItem(
                    menu_item_id=line.menu_item_id,
                    item_name_snapshot=line.item_name_snapshot,
                    quantity=line.quantity,
                    unit_price=line.unit_price,
                    modifiers_json=line.modifiers_json,
                    special_instructions=line.special_instructions,
                    line_total=line.line_total,
                )
            )
        order.subtotal = pricing.subtotal
        order.delivery_fee = pricing.delivery_fee
        order.total_amount = pricing.total_amount
        order.delivery_zone_id = pricing.delivery_zone.id if pricing.delivery_zone else None
        order.delivery_zone_name = pricing.delivery_zone.name if pricing.delivery_zone else None
    else:
        # Recalculate delivery fee if zone changed
        if payload.fulfillment_type.value == "delivery":
            if payload.delivery_zone_id is None or not (payload.delivery_address or "").strip():
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Delivery zone and address are required for delivery.",
                )
            zone = db.scalar(
                select(DeliveryZone).where(
                    DeliveryZone.id == payload.delivery_zone_id,
                    DeliveryZone.branch_id == order.branch_id,
                    DeliveryZone.is_active.is_(True),
                )
            )
            if zone is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid delivery zone for this branch.",
                )
            order.delivery_zone_id = zone.id
            order.delivery_zone_name = zone.name
            order.delivery_fee = zone.fee
        else:
            order.delivery_zone_id = None
            order.delivery_zone_name = None
            order.delivery_fee = order.subtotal * 0
        order.total_amount = order.subtotal + order.delivery_fee

    order.customer_name = payload.customer_name.strip()
    order.customer_phone = payload.customer_phone.strip()
    order.fulfillment_type = payload.fulfillment_type
    order.delivery_address = (
        payload.delivery_address.strip() if payload.delivery_address else None
    )
    order.status = OrderStatus.AWAITING_TRANSFER
    order.payment_status = PaymentStatus.UNPAID
    db.commit()
    db.refresh(order)
    return _serialize_public_order(order)


@router.post("/orders/{order_code}/receipt", response_model=OrderPublicOut)
async def upload_order_receipt(
    order_code: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
) -> OrderPublicOut:
    order = db.scalar(
        select(Order)
        .options(selectinload(Order.items), selectinload(Order.branch))
        .where(Order.order_code == order_code.upper())
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")
    if order.status != OrderStatus.AWAITING_TRANSFER:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot upload receipt while order is '{order.status.value}'.",
        )

    receipt_url = await save_receipt_file(order.order_code, file)
    order.receipt_url = receipt_url
    order.rejection_reason = None
    order.status = OrderStatus.AWAITING_VERIFICATION
    order.payment_status = PaymentStatus.PENDING_VERIFICATION
    db.commit()
    db.refresh(order)
    return _serialize_public_order(order)
