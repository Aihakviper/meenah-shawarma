from decimal import Decimal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.deps import ensure_branch_access, get_current_user, require_roles
from app.models import (
    AuditLog,
    BranchRawMaterialStock,
    InventoryMovement,
    InventoryMovementType,
    MenuItem,
    MenuItemRecipe,
    RawMaterial,
    User,
    UserRole,
)
from app.schemas.inventory import (
    BranchInventoryUpdateRequest,
    BranchRawMaterialOut,
    InventoryMovementCreateRequest,
    InventoryMovementOut,
    MenuItemRecipeOut,
    MenuItemRecipeUpdateRequest,
    RawMaterialCreateRequest,
)
from app.services.inventory_service import apply_inventory_movement

router = APIRouter(prefix="/api/v1/admin", tags=["admin-inventory"])


def _serialize_branch_stock(
    stock: BranchRawMaterialStock, raw: RawMaterial
) -> BranchRawMaterialOut:
    return BranchRawMaterialOut(
        raw_material_id=raw.id,
        branch_id=stock.branch_id,
        name=raw.name,
        category=raw.category,
        unit=raw.unit,
        current_qty=stock.current_qty,
        reorder_level=stock.reorder_level,
        unit_cost=stock.unit_cost,
        is_low_stock=Decimal(stock.current_qty) <= Decimal(stock.reorder_level),
        updated_at=stock.updated_at,
    )


@router.get("/branches/{branch_id}/inventory", response_model=list[BranchRawMaterialOut])
def list_branch_inventory(
    branch_id: UUID,
    low_stock_only: bool = Query(default=False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[BranchRawMaterialOut]:
    ensure_branch_access(current_user, branch_id)

    rows = db.execute(
        select(BranchRawMaterialStock, RawMaterial)
        .join(RawMaterial, BranchRawMaterialStock.raw_material_id == RawMaterial.id)
        .where(
            BranchRawMaterialStock.branch_id == branch_id,
            RawMaterial.is_active.is_(True),
        )
        .order_by(RawMaterial.category, RawMaterial.name)
    ).all()

    results = [_serialize_branch_stock(stock, raw) for stock, raw in rows]
    if low_stock_only:
        results = [r for r in results if r.is_low_stock]
    return results


@router.post(
    "/branches/{branch_id}/inventory/items",
    response_model=BranchRawMaterialOut,
    status_code=status.HTTP_201_CREATED,
)
def create_branch_raw_material(
    branch_id: UUID,
    payload: RawMaterialCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> BranchRawMaterialOut:
    ensure_branch_access(current_user, branch_id)

    clean_name = payload.name.strip()
    raw = db.scalar(select(RawMaterial).where(RawMaterial.name == clean_name))
    if raw is None:
        raw = RawMaterial(
            name=clean_name,
            category=payload.category.strip(),
            unit=payload.unit.strip(),
            is_active=True,
        )
        db.add(raw)
        db.flush()

    existing_stock = db.scalar(
        select(BranchRawMaterialStock).where(
            BranchRawMaterialStock.branch_id == branch_id,
            BranchRawMaterialStock.raw_material_id == raw.id,
        )
    )
    if existing_stock is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Raw material '{raw.name}' already exists in this branch's inventory.",
        )

    stock = BranchRawMaterialStock(
        branch_id=branch_id,
        raw_material_id=raw.id,
        current_qty=payload.initial_qty,
        reorder_level=payload.reorder_level,
        unit_cost=payload.unit_cost,
        updated_by=current_user.id,
    )
    db.add(stock)
    db.flush()

    if payload.initial_qty > Decimal("0"):
        db.add(
            InventoryMovement(
                branch_id=branch_id,
                raw_material_id=raw.id,
                movement_type=InventoryMovementType.RESTOCK,
                quantity_delta=payload.initial_qty,
                balance_after=payload.initial_qty,
                unit_cost=payload.unit_cost,
                note="Opening stock balance",
                actor_id=current_user.id,
            )
        )

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=branch_id,
            action="raw_material_added_to_branch",
            entity_type="raw_material",
            entity_id=str(raw.id),
            metadata_json={
                "name": raw.name,
                "initial_qty": str(payload.initial_qty),
                "reorder_level": str(payload.reorder_level),
            },
        )
    )
    db.commit()
    db.refresh(stock)
    return _serialize_branch_stock(stock, raw)


@router.patch(
    "/branches/{branch_id}/inventory/{raw_material_id}",
    response_model=BranchRawMaterialOut,
)
def update_branch_inventory_settings(
    branch_id: UUID,
    raw_material_id: UUID,
    payload: BranchInventoryUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> BranchRawMaterialOut:
    ensure_branch_access(current_user, branch_id)

    row = db.execute(
        select(BranchRawMaterialStock, RawMaterial)
        .join(RawMaterial, BranchRawMaterialStock.raw_material_id == RawMaterial.id)
        .where(
            BranchRawMaterialStock.branch_id == branch_id,
            BranchRawMaterialStock.raw_material_id == raw_material_id,
        )
    ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Branch raw material not found."
        )

    stock, raw = row
    if payload.reorder_level is not None:
        stock.reorder_level = payload.reorder_level
    if payload.unit_cost is not None:
        stock.unit_cost = payload.unit_cost
    stock.updated_by = current_user.id

    db.commit()
    db.refresh(stock)
    return _serialize_branch_stock(stock, raw)


@router.post(
    "/branches/{branch_id}/inventory/{raw_material_id}/movements",
    response_model=InventoryMovementOut,
    status_code=status.HTTP_201_CREATED,
)
def record_inventory_movement(
    branch_id: UUID,
    raw_material_id: UUID,
    payload: InventoryMovementCreateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER, UserRole.KITCHEN)
    ),
) -> InventoryMovementOut:
    ensure_branch_access(current_user, branch_id)

    # Kitchen can log daily usage/wastage, but only Managers+ can restock or adjust counts
    if current_user.role == UserRole.KITCHEN and payload.movement_type not in (
        InventoryMovementType.USAGE,
        InventoryMovementType.WASTAGE,
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Kitchen staff can only record usage or wastage movements.",
        )

    raw = db.scalar(select(RawMaterial).where(RawMaterial.id == raw_material_id))
    if raw is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Raw material not found.")

    _, movement = apply_inventory_movement(
        db,
        branch_id=branch_id,
        raw_material_id=raw_material_id,
        movement_type=payload.movement_type,
        quantity=payload.quantity,
        unit_cost=payload.unit_cost,
        note=payload.note,
        actor_id=current_user.id,
    )
    db.commit()
    db.refresh(movement)

    return InventoryMovementOut(
        id=movement.id,
        branch_id=movement.branch_id,
        raw_material_id=movement.raw_material_id,
        raw_material_name=raw.name,
        unit=raw.unit,
        movement_type=movement.movement_type,
        quantity_delta=movement.quantity_delta,
        balance_after=movement.balance_after,
        unit_cost=movement.unit_cost,
        reference_order_id=movement.reference_order_id,
        note=movement.note,
        actor_id=movement.actor_id,
        created_at=movement.created_at,
    )


@router.get(
    "/branches/{branch_id}/inventory/movements",
    response_model=list[InventoryMovementOut],
)
def list_inventory_movements(
    branch_id: UUID,
    raw_material_id: UUID | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> list[InventoryMovementOut]:
    ensure_branch_access(current_user, branch_id)

    query = (
        select(InventoryMovement, RawMaterial)
        .join(RawMaterial, InventoryMovement.raw_material_id == RawMaterial.id)
        .where(InventoryMovement.branch_id == branch_id)
        .order_by(InventoryMovement.created_at.desc())
        .limit(limit)
    )
    if raw_material_id is not None:
        query = query.where(InventoryMovement.raw_material_id == raw_material_id)

    rows = db.execute(query).all()
    return [
        InventoryMovementOut(
            id=mov.id,
            branch_id=mov.branch_id,
            raw_material_id=mov.raw_material_id,
            raw_material_name=raw.name,
            unit=raw.unit,
            movement_type=mov.movement_type,
            quantity_delta=mov.quantity_delta,
            balance_after=mov.balance_after,
            unit_cost=mov.unit_cost,
            reference_order_id=mov.reference_order_id,
            note=mov.note,
            actor_id=mov.actor_id,
            created_at=mov.created_at,
        )
        for mov, raw in rows
    ]


@router.get("/menu-items/{menu_item_id}/recipe", response_model=list[MenuItemRecipeOut])
def get_menu_item_recipe(
    menu_item_id: UUID,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
) -> list[MenuItemRecipeOut]:
    rows = db.execute(
        select(MenuItemRecipe, RawMaterial)
        .join(RawMaterial, MenuItemRecipe.raw_material_id == RawMaterial.id)
        .where(MenuItemRecipe.menu_item_id == menu_item_id)
        .order_by(RawMaterial.name)
    ).all()
    return [
        MenuItemRecipeOut(
            menu_item_id=recipe.menu_item_id,
            raw_material_id=raw.id,
            raw_material_name=raw.name,
            unit=raw.unit,
            quantity_required=recipe.quantity_required,
        )
        for recipe, raw in rows
    ]


@router.put("/menu-items/{menu_item_id}/recipe", response_model=list[MenuItemRecipeOut])
def replace_menu_item_recipe(
    menu_item_id: UUID,
    payload: MenuItemRecipeUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> list[MenuItemRecipeOut]:
    menu_item = db.scalar(select(MenuItem).where(MenuItem.id == menu_item_id))
    if menu_item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found.")

    raw_ids = [ing.raw_material_id for ing in payload.ingredients]
    if len(raw_ids) != len(set(raw_ids)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Duplicate raw_material_id entries in recipe.",
        )

    if raw_ids:
        found = db.scalars(select(RawMaterial).where(RawMaterial.id.in_(raw_ids))).all()
        if len(found) != len(raw_ids):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="One or more raw materials in recipe were not found.",
            )

    existing = db.scalars(
        select(MenuItemRecipe).where(MenuItemRecipe.menu_item_id == menu_item_id)
    ).all()
    for row in existing:
        db.delete(row)
    db.flush()

    for ing in payload.ingredients:
        db.add(
            MenuItemRecipe(
                menu_item_id=menu_item_id,
                raw_material_id=ing.raw_material_id,
                quantity_required=ing.quantity_required,
            )
        )

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=current_user.branch_id,
            action="menu_item_recipe_updated",
            entity_type="menu_item",
            entity_id=str(menu_item_id),
            metadata_json={
                "ingredient_count": len(payload.ingredients),
            },
        )
    )
    db.commit()
    return get_menu_item_recipe(menu_item_id=menu_item_id, db=db, _=current_user)
