from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import ensure_branch_access, get_current_user, require_roles
from app.models import (
    AuditLog,
    BranchMenuStock,
    FulfillmentType,
    MenuItem,
    Order,
    OrderSource,
    OrderStatus,
    PaymentStatus,
    User,
    UserRole,
)
from app.schemas.orders import (
    OrderAdminOut,
    OrderStatusUpdateRequest,
    OrderVerifyRequest,
    StockToggleRequest,
)
from app.services.inventory_service import deduct_inventory_for_approved_order
from app.utils.storage import resolve_storage_url

router = APIRouter(prefix="/api/v1/admin", tags=["admin-orders"])


def _serialize_admin_order(order: Order) -> OrderAdminOut:
    out = OrderAdminOut.model_validate(order)
    out.receipt_url = resolve_storage_url(order.receipt_url)
    return out

KITCHEN_VISIBLE_STATUSES = {
    OrderStatus.PREPARING,
    OrderStatus.READY,
    OrderStatus.OUT_FOR_DELIVERY,
    OrderStatus.DELIVERED,
}

ALLOWED_STATUS_TRANSITIONS: dict[OrderStatus, set[OrderStatus]] = {
    OrderStatus.PREPARING: {OrderStatus.READY},
    OrderStatus.READY: {OrderStatus.OUT_FOR_DELIVERY, OrderStatus.DELIVERED},
    OrderStatus.OUT_FOR_DELIVERY: {OrderStatus.DELIVERED},
    OrderStatus.AWAITING_TRANSFER: {OrderStatus.CANCELLED},
    OrderStatus.AWAITING_VERIFICATION: {OrderStatus.CANCELLED},
    OrderStatus.DRAFT: {OrderStatus.CANCELLED, OrderStatus.EXPIRED},
}


@router.get("/orders", response_model=list[OrderAdminOut])
def list_admin_orders(
    branch_id: UUID | None = Query(default=None),
    order_status: OrderStatus | None = Query(default=None, alias="status"),
    payment_status: PaymentStatus | None = Query(default=None),
    source: OrderSource | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[OrderAdminOut]:
    query = select(Order).options(selectinload(Order.items)).order_by(Order.created_at.desc())

    if current_user.role == UserRole.SUPER_ADMIN:
        if branch_id is not None:
            query = query.where(Order.branch_id == branch_id)
    else:
        if branch_id is not None:
            ensure_branch_access(current_user, branch_id)
        query = query.where(Order.branch_id == current_user.branch_id)

    # Kitchen only sees verified orders
    if current_user.role == UserRole.KITCHEN:
        query = query.where(Order.status.in_(KITCHEN_VISIBLE_STATUSES))

    if order_status is not None:
        query = query.where(Order.status == order_status)
    if payment_status is not None:
        query = query.where(Order.payment_status == payment_status)
    if source is not None:
        query = query.where(Order.source == source)

    orders = db.scalars(query).all()
    return [_serialize_admin_order(o) for o in orders]


@router.post("/orders/{order_id}/verify", response_model=dict)
def verify_order_payment(
    order_id: UUID,
    payload: OrderVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER, UserRole.CASHIER)
    ),
) -> dict:
    order = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    ensure_branch_access(current_user, order.branch_id)

    if order.status != OrderStatus.AWAITING_VERIFICATION:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Order '{order.order_code}' is not awaiting verification (current: {order.status.value}).",
        )

    low_stock_alerts: list[str] = []
    if payload.approved:
        order.status = OrderStatus.PREPARING
        order.payment_status = PaymentStatus.PAID
        order.rejection_reason = None
        low_stock_alerts = deduct_inventory_for_approved_order(
            db, order=order, actor_id=current_user.id
        )
        action = "order_payment_approved"
    else:
        reason = (payload.rejection_reason or "").strip() or "Transfer could not be verified. Please re-upload."
        order.status = OrderStatus.AWAITING_TRANSFER
        order.payment_status = PaymentStatus.REJECTED
        order.rejection_reason = reason
        action = "order_payment_rejected"

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=order.branch_id,
            action=action,
            entity_type="order",
            entity_id=str(order.id),
            metadata_json={
                "order_code": order.order_code,
                "approved": payload.approved,
                "rejection_reason": order.rejection_reason,
                "low_stock_alerts": low_stock_alerts,
            },
        )
    )
    db.commit()
    db.refresh(order)

    return {
        "order": _serialize_admin_order(order).model_dump(mode="json"),
        "low_stock_alerts": low_stock_alerts,
    }


@router.patch("/orders/{order_id}/status", response_model=OrderAdminOut)
def update_order_status(
    order_id: UUID,
    payload: OrderStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER, UserRole.KITCHEN)
    ),
) -> OrderAdminOut:
    order = db.scalar(
        select(Order).options(selectinload(Order.items)).where(Order.id == order_id)
    )
    if order is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Order not found.")

    ensure_branch_access(current_user, order.branch_id)

    allowed = ALLOWED_STATUS_TRANSITIONS.get(order.status, set())
    if payload.status not in allowed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Cannot transition order from '{order.status.value}' to '{payload.status.value}'.",
        )
    if (
        order.status == OrderStatus.READY
        and payload.status == OrderStatus.DELIVERED
        and order.fulfillment_type == FulfillmentType.DELIVERY
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Delivery orders must move to 'out_for_delivery' before 'delivered'.",
        )

    previous_status = order.status
    order.status = payload.status
    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=order.branch_id,
            action="order_status_updated",
            entity_type="order",
            entity_id=str(order.id),
            metadata_json={
                "order_code": order.order_code,
                "from": previous_status.value,
                "to": payload.status.value,
            },
        )
    )
    db.commit()
    db.refresh(order)
    return _serialize_admin_order(order)


@router.patch("/branches/{branch_id}/stock/{item_id}")
def toggle_branch_menu_stock(
    branch_id: UUID,
    item_id: UUID,
    payload: StockToggleRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER, UserRole.KITCHEN)
    ),
) -> dict:
    ensure_branch_access(current_user, branch_id)

    menu_item = db.scalar(select(MenuItem).where(MenuItem.id == item_id))
    if menu_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found.")

    stock = db.scalar(
        select(BranchMenuStock).where(
            BranchMenuStock.branch_id == branch_id,
            BranchMenuStock.menu_item_id == item_id,
        )
    )
    if stock is None:
        stock = BranchMenuStock(
            branch_id=branch_id,
            menu_item_id=item_id,
            is_available=payload.is_available,
            updated_by=current_user.id,
        )
        db.add(stock)
    else:
        stock.is_available = payload.is_available
        stock.updated_by = current_user.id

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=branch_id,
            action="menu_stock_toggled",
            entity_type="menu_item",
            entity_id=str(item_id),
            metadata_json={
                "item_name": menu_item.name,
                "is_available": payload.is_available,
            },
        )
    )
    db.commit()
    return {
        "branch_id": str(branch_id),
        "menu_item_id": str(item_id),
        "item_name": menu_item.name,
        "is_available": payload.is_available,
    }
