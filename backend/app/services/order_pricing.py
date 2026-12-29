from dataclasses import dataclass
from decimal import Decimal
from typing import Any
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    Branch,
    BranchMenuStock,
    DeliveryZone,
    FulfillmentType,
    MenuItem,
    Modifier,
    ModifierSelectionType,
)
from app.schemas.orders import OrderItemCreate


@dataclass
class PricedLineItem:
    menu_item_id: UUID
    item_name_snapshot: str
    quantity: int
    unit_price: Decimal
    modifiers_json: list[dict[str, Any]]
    special_instructions: str | None
    line_total: Decimal


@dataclass
class PricedOrderCalculation:
    branch: Branch
    delivery_zone: DeliveryZone | None
    items: list[PricedLineItem]
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal


def calculate_order_pricing(
    db: Session,
    *,
    branch_id: UUID,
    fulfillment_type: FulfillmentType,
    delivery_zone_id: UUID | None,
    delivery_address: str | None,
    requested_items: list[OrderItemCreate],
) -> PricedOrderCalculation:
    branch = db.scalar(select(Branch).where(Branch.id == branch_id, Branch.is_active.is_(True)))
    if branch is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Selected branch was not found or is inactive.",
        )

    delivery_zone: DeliveryZone | None = None
    delivery_fee = Decimal("0.00")
    if fulfillment_type == FulfillmentType.DELIVERY:
        if delivery_zone_id is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Delivery zone is required for delivery orders.",
            )
        if not delivery_address or not delivery_address.strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Delivery address / landmark is required for delivery orders.",
            )
        delivery_zone = db.scalar(
            select(DeliveryZone).where(
                DeliveryZone.id == delivery_zone_id,
                DeliveryZone.branch_id == branch.id,
                DeliveryZone.is_active.is_(True),
            )
        )
        if delivery_zone is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected delivery zone is invalid for this branch.",
            )
        delivery_fee = Decimal(delivery_zone.fee)

    # Batch-fetch requested menu items & branch stock
    menu_ids = list({req.menu_item_id for req in requested_items})
    menu_rows = db.scalars(
        select(MenuItem).where(MenuItem.id.in_(menu_ids), MenuItem.is_active.is_(True))
    ).all()
    menu_map = {m.id: m for m in menu_rows}

    stock_rows = db.scalars(
        select(BranchMenuStock).where(
            BranchMenuStock.branch_id == branch.id,
            BranchMenuStock.menu_item_id.in_(menu_ids),
        )
    ).all()
    stock_map = {s.menu_item_id: s.is_available for s in stock_rows}

    all_mod_ids = list({mid for req in requested_items for mid in req.modifier_ids})
    mod_map: dict[UUID, Modifier] = {}
    if all_mod_ids:
        mod_rows = db.scalars(
            select(Modifier).where(Modifier.id.in_(all_mod_ids), Modifier.is_active.is_(True))
        ).all()
        mod_map = {m.id: m for m in mod_rows}

    priced_items: list[PricedLineItem] = []
    subtotal = Decimal("0.00")

    for req in requested_items:
        menu_item = menu_map.get(req.menu_item_id)
        if menu_item is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Menu item {req.menu_item_id} is unavailable.",
            )
        if stock_map.get(menu_item.id, True) is False:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"'{menu_item.name}' is currently sold out at {branch.name}.",
            )

        # Deduplicate & validate modifiers
        seen_single_groups: set[str] = set()
        modifiers_snapshot: list[dict[str, Any]] = []
        modifiers_total = Decimal("0.00")

        for mod_id in dict.fromkeys(req.modifier_ids):
            mod = mod_map.get(mod_id)
            if mod is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Modifier {mod_id} is invalid or inactive.",
                )
            if mod.applicable_category and mod.applicable_category != menu_item.category:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Modifier '{mod.name}' cannot be applied to '{menu_item.name}'.",
                )
            if mod.selection_type == ModifierSelectionType.SINGLE:
                if mod.group_name in seen_single_groups:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Only one '{mod.group_name}' option may be selected per item.",
                    )
                seen_single_groups.add(mod.group_name)

            mod_price = Decimal(mod.price)
            modifiers_total += mod_price
            modifiers_snapshot.append(
                {
                    "id": str(mod.id),
                    "group_name": mod.group_name,
                    "name": mod.name,
                    "price": str(mod_price),
                }
            )

        unit_price = Decimal(menu_item.base_price)
        line_total = (unit_price + modifiers_total) * req.quantity
        subtotal += line_total
        priced_items.append(
            PricedLineItem(
                menu_item_id=menu_item.id,
                item_name_snapshot=menu_item.name,
                quantity=req.quantity,
                unit_price=unit_price,
                modifiers_json=modifiers_snapshot,
                special_instructions=req.special_instructions.strip() if req.special_instructions else None,
                line_total=line_total,
            )
        )

    total_amount = subtotal + delivery_fee
    return PricedOrderCalculation(
        branch=branch,
        delivery_zone=delivery_zone,
        items=priced_items,
        subtotal=subtotal,
        delivery_fee=delivery_fee,
        total_amount=total_amount,
    )
