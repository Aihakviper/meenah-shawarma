from decimal import Decimal
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog,
    BranchRawMaterialStock,
    InventoryMovement,
    InventoryMovementType,
    MenuItemRecipe,
    Order,
    RawMaterial,
)


def apply_inventory_movement(
    db: Session,
    *,
    branch_id: UUID,
    raw_material_id: UUID,
    movement_type: InventoryMovementType,
    quantity: Decimal,
    actor_id: UUID | None,
    unit_cost: Decimal | None = None,
    note: str | None = None,
    reference_order_id: UUID | None = None,
) -> tuple[BranchRawMaterialStock, InventoryMovement]:
    if movement_type == InventoryMovementType.ORDER_DEDUCTION:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="order_deduction movements are generated automatically upon order approval.",
        )

    stock = db.scalar(
        select(BranchRawMaterialStock).where(
            BranchRawMaterialStock.branch_id == branch_id,
            BranchRawMaterialStock.raw_material_id == raw_material_id,
        )
    )
    if stock is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Raw material stock entry not found for this branch.",
        )

    if movement_type == InventoryMovementType.RESTOCK:
        if quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Restock quantity must be greater than zero.",
            )
        delta = quantity
        if unit_cost is not None:
            stock.unit_cost = unit_cost
    elif movement_type in (InventoryMovementType.USAGE, InventoryMovementType.WASTAGE):
        if quantity <= 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{movement_type.value.capitalize()} quantity must be greater than zero.",
            )
        delta = -quantity
    elif movement_type == InventoryMovementType.ADJUSTMENT:
        if quantity == 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Adjustment delta cannot be zero.",
            )
        delta = quantity
    else:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid movement type.")

    new_balance = Decimal(stock.current_qty) + delta
    if new_balance < Decimal("0.000"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Insufficient raw material stock (current: {stock.current_qty}, delta: {delta}).",
        )

    stock.current_qty = new_balance
    stock.updated_by = actor_id

    movement = InventoryMovement(
        branch_id=branch_id,
        raw_material_id=raw_material_id,
        movement_type=movement_type,
        quantity_delta=delta,
        balance_after=new_balance,
        unit_cost=unit_cost if unit_cost is not None else stock.unit_cost,
        reference_order_id=reference_order_id,
        note=note.strip() if note else None,
        actor_id=actor_id,
    )
    db.add(movement)
    db.add(
        AuditLog(
            actor_id=actor_id,
            branch_id=branch_id,
            action=f"inventory_{movement_type.value}",
            entity_type="raw_material",
            entity_id=str(raw_material_id),
            metadata_json={
                "delta": str(delta),
                "balance_after": str(new_balance),
                "note": note,
            },
        )
    )
    db.flush()
    return stock, movement


def deduct_inventory_for_approved_order(
    db: Session,
    *,
    order: Order,
    actor_id: UUID | None,
) -> list[str]:
    """Deduct linked recipe raw materials for a verified order. Returns low-stock material names."""
    if not order.items:
        return []

    menu_ids = list({item.menu_item_id for item in order.items})
    recipes = db.scalars(
        select(MenuItemRecipe).where(MenuItemRecipe.menu_item_id.in_(menu_ids))
    ).all()
    if not recipes:
        return []

    recipes_by_item: dict[UUID, list[MenuItemRecipe]] = {}
    for recipe in recipes:
        recipes_by_item.setdefault(recipe.menu_item_id, []).append(recipe)

    # Aggregate total required quantity per raw material across the entire order
    consumption_by_material: dict[UUID, Decimal] = {}
    for order_item in order.items:
        for recipe in recipes_by_item.get(order_item.menu_item_id, []):
            used = Decimal(recipe.quantity_required) * order_item.quantity
            consumption_by_material[recipe.raw_material_id] = (
                consumption_by_material.get(recipe.raw_material_id, Decimal("0.000")) + used
            )

    if not consumption_by_material:
        return []

    material_ids = list(consumption_by_material.keys())
    stock_rows = db.scalars(
        select(BranchRawMaterialStock).where(
            BranchRawMaterialStock.branch_id == order.branch_id,
            BranchRawMaterialStock.raw_material_id.in_(material_ids),
        )
    ).all()
    stock_map = {s.raw_material_id: s for s in stock_rows}

    raw_rows = db.scalars(
        select(RawMaterial).where(RawMaterial.id.in_(material_ids))
    ).all()
    raw_name_map = {r.id: r.name for r in raw_rows}

    low_stock_alerts: list[str] = []
    for raw_material_id, required_qty in consumption_by_material.items():
        stock = stock_map.get(raw_material_id)
        if stock is None:
            continue

        # Never block a paid kitchen order on stale inventory counts; floor at zero
        new_balance = max(Decimal("0.000"), Decimal(stock.current_qty) - required_qty)
        stock.current_qty = new_balance
        stock.updated_by = actor_id

        db.add(
            InventoryMovement(
                branch_id=order.branch_id,
                raw_material_id=raw_material_id,
                movement_type=InventoryMovementType.ORDER_DEDUCTION,
                quantity_delta=-required_qty,
                balance_after=new_balance,
                unit_cost=stock.unit_cost,
                reference_order_id=order.id,
                note=f"Auto-deducted for verified order {order.order_code}",
                actor_id=actor_id,
            )
        )
        if new_balance <= Decimal(stock.reorder_level):
            low_stock_alerts.append(raw_name_map.get(raw_material_id, str(raw_material_id)))

    db.flush()
    return low_stock_alerts
