from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import ensure_branch_access, require_roles
from app.core.security import hash_password
from app.models import (
    AuditLog,
    Branch,
    BranchMenuStock,
    DeliveryZone,
    MenuItem,
    MenuItemRecipe,
    Modifier,
    User,
    UserRole,
)
from app.schemas.admin_catalog import (
    BranchAdminOut,
    BranchCreate,
    BranchUpdate,
    DeliveryZoneAdminOut,
    DeliveryZoneCreate,
    DeliveryZoneUpdate,
    MenuItemAdminOut,
    MenuItemCreate,
    MenuItemUpdate,
    ModifierAdminOut,
    ModifierCreate,
    StaffUserAdminOut,
    StaffUserCreate,
    StaffUserUpdate,
)

router = APIRouter(prefix="/api/v1/admin", tags=["admin-management"])


# ==============================================================================
# Branches & Bank Details
# ==============================================================================
@router.get("/branches", response_model=list[BranchAdminOut])
def list_admin_branches(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> list[BranchAdminOut]:
    query = select(Branch).options(selectinload(Branch.delivery_zones)).order_by(Branch.name)
    if current_user.role != UserRole.SUPER_ADMIN:
        query = query.where(Branch.id == current_user.branch_id)
    branches = db.scalars(query).all()
    return [BranchAdminOut.model_validate(b) for b in branches]


@router.post("/branches", response_model=BranchAdminOut, status_code=status.HTTP_201_CREATED)
def create_branch(
    payload: BranchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN)),
) -> BranchAdminOut:
    existing = db.scalar(select(Branch.id).where(Branch.slug == payload.slug))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Branch slug '{payload.slug}' already exists.",
        )

    branch = Branch(
        name=payload.name.strip(),
        state=payload.state.strip(),
        slug=payload.slug.strip().lower(),
        address=payload.address.strip(),
        phone=payload.phone.strip(),
        bank_name=payload.bank_name.strip(),
        account_number=payload.account_number.strip(),
        account_name=payload.account_name.strip(),
        opening_hours_json=payload.opening_hours_json,
        is_active=True,
    )
    db.add(branch)
    db.flush()

    # Initialize stock entries for all existing active menu items
    menu_ids = db.scalars(select(MenuItem.id).where(MenuItem.is_active.is_(True))).all()
    for mid in menu_ids:
        db.add(BranchMenuStock(branch_id=branch.id, menu_item_id=mid, is_available=True))

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=branch.id,
            action="branch_created",
            entity_type="branch",
            entity_id=str(branch.id),
            metadata_json={"slug": branch.slug, "state": branch.state},
        )
    )
    db.commit()
    loaded = db.scalar(
        select(Branch).options(selectinload(Branch.delivery_zones)).where(Branch.id == branch.id)
    )
    return BranchAdminOut.model_validate(loaded)


@router.patch("/branches/{branch_id}", response_model=BranchAdminOut)
def update_branch(
    branch_id: UUID,
    payload: BranchUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> BranchAdminOut:
    ensure_branch_access(current_user, branch_id)
    branch = db.scalar(
        select(Branch).options(selectinload(Branch.delivery_zones)).where(Branch.id == branch_id)
    )
    if branch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "is_active" in updates and current_user.role != UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only super_admin can activate or deactivate branches.",
        )

    for field, value in updates.items():
        setattr(branch, field, value.strip() if isinstance(value, str) else value)

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=branch.id,
            action="branch_updated",
            entity_type="branch",
            entity_id=str(branch.id),
            metadata_json={"fields": list(updates.keys())},
        )
    )
    db.commit()
    db.refresh(branch)
    return BranchAdminOut.model_validate(branch)


# ==============================================================================
# Delivery Zones & Location Pricing
# ==============================================================================
@router.post(
    "/branches/{branch_id}/zones",
    response_model=DeliveryZoneAdminOut,
    status_code=status.HTTP_201_CREATED,
)
def create_delivery_zone(
    branch_id: UUID,
    payload: DeliveryZoneCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> DeliveryZoneAdminOut:
    ensure_branch_access(current_user, branch_id)
    branch = db.scalar(select(Branch.id).where(Branch.id == branch_id))
    if branch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found.")

    clean_name = payload.name.strip()
    dup = db.scalar(
        select(DeliveryZone.id).where(
            DeliveryZone.branch_id == branch_id, DeliveryZone.name == clean_name
        )
    )
    if dup is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Delivery zone '{clean_name}' already exists for this branch.",
        )

    zone = DeliveryZone(
        branch_id=branch_id,
        name=clean_name,
        fee=payload.fee,
        is_active=payload.is_active,
    )
    db.add(zone)
    db.flush()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=branch_id,
            action="delivery_zone_created",
            entity_type="delivery_zone",
            entity_id=str(zone.id),
            metadata_json={"name": zone.name, "fee": str(zone.fee)},
        )
    )
    db.commit()
    db.refresh(zone)
    return DeliveryZoneAdminOut.model_validate(zone)


@router.patch("/branches/{branch_id}/zones/{zone_id}", response_model=DeliveryZoneAdminOut)
def update_delivery_zone(
    branch_id: UUID,
    zone_id: UUID,
    payload: DeliveryZoneUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> DeliveryZoneAdminOut:
    ensure_branch_access(current_user, branch_id)
    zone = db.scalar(
        select(DeliveryZone).where(DeliveryZone.id == zone_id, DeliveryZone.branch_id == branch_id)
    )
    if zone is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Delivery zone not found.")

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"]:
        clean_name = updates["name"].strip()
        dup = db.scalar(
            select(DeliveryZone.id).where(
                DeliveryZone.branch_id == branch_id,
                DeliveryZone.name == clean_name,
                DeliveryZone.id != zone_id,
            )
        )
        if dup is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Delivery zone '{clean_name}' already exists for this branch.",
            )
        zone.name = clean_name
    if "fee" in updates:
        zone.fee = updates["fee"]
    if "is_active" in updates:
        zone.is_active = updates["is_active"]

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=branch_id,
            action="delivery_zone_updated",
            entity_type="delivery_zone",
            entity_id=str(zone.id),
            metadata_json={"name": zone.name, "fee": str(zone.fee), "is_active": zone.is_active},
        )
    )
    db.commit()
    db.refresh(zone)
    return DeliveryZoneAdminOut.model_validate(zone)


# ==============================================================================
# Master Menu Items & Modifiers
# ==============================================================================
@router.get("/menu-items", response_model=list[MenuItemAdminOut])
def list_admin_menu_items(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> list[MenuItemAdminOut]:
    items = db.scalars(select(MenuItem).order_by(MenuItem.category, MenuItem.name)).all()
    counts = dict(
        db.execute(
            select(MenuItemRecipe.menu_item_id, func.count(MenuItemRecipe.id)).group_by(
                MenuItemRecipe.menu_item_id
            )
        ).all()
    )
    result = []
    for item in items:
        out = MenuItemAdminOut.model_validate(item)
        out.recipe_count = int(counts.get(item.id, 0))
        result.append(out)
    return result


@router.post("/menu-items", response_model=MenuItemAdminOut, status_code=status.HTTP_201_CREATED)
def create_menu_item(
    payload: MenuItemCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> MenuItemAdminOut:
    item = MenuItem(
        category=payload.category.strip(),
        name=payload.name.strip(),
        description=payload.description.strip() if payload.description else None,
        base_price=payload.base_price,
        image_url=payload.image_url.strip() if payload.image_url else None,
        is_active=True,
    )
    db.add(item)
    db.flush()

    # Auto-create available stock entries for all active branches
    branch_ids = db.scalars(select(Branch.id).where(Branch.is_active.is_(True))).all()
    for bid in branch_ids:
        db.add(
            BranchMenuStock(
                branch_id=bid,
                menu_item_id=item.id,
                is_available=True,
                updated_by=current_user.id,
            )
        )

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=current_user.branch_id,
            action="menu_item_created",
            entity_type="menu_item",
            entity_id=str(item.id),
            metadata_json={"name": item.name, "base_price": str(item.base_price)},
        )
    )
    db.commit()
    db.refresh(item)
    return MenuItemAdminOut.model_validate(item)


@router.patch("/menu-items/{item_id}", response_model=MenuItemAdminOut)
def update_menu_item(
    item_id: UUID,
    payload: MenuItemUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> MenuItemAdminOut:
    item = db.scalar(select(MenuItem).where(MenuItem.id == item_id))
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Menu item not found.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        setattr(item, field, value.strip() if isinstance(value, str) else value)

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=current_user.branch_id,
            action="menu_item_updated",
            entity_type="menu_item",
            entity_id=str(item.id),
            metadata_json={"fields": list(updates.keys()), "base_price": str(item.base_price)},
        )
    )
    db.commit()
    db.refresh(item)
    recipe_count = db.scalar(
        select(func.count(MenuItemRecipe.id)).where(MenuItemRecipe.menu_item_id == item.id)
    )
    out = MenuItemAdminOut.model_validate(item)
    out.recipe_count = int(recipe_count or 0)
    return out


@router.post("/modifiers", response_model=ModifierAdminOut, status_code=status.HTTP_201_CREATED)
def create_modifier(
    payload: ModifierCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> ModifierAdminOut:
    mod = Modifier(
        group_name=payload.group_name.strip(),
        name=payload.name.strip(),
        price=payload.price,
        applicable_category=payload.applicable_category.strip()
        if payload.applicable_category
        else None,
        selection_type=payload.selection_type,
        is_active=True,
    )
    db.add(mod)
    db.flush()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=current_user.branch_id,
            action="modifier_created",
            entity_type="modifier",
            entity_id=str(mod.id),
            metadata_json={"group_name": mod.group_name, "name": mod.name, "price": str(mod.price)},
        )
    )
    db.commit()
    db.refresh(mod)
    return ModifierAdminOut.model_validate(mod)


# ==============================================================================
# Staff Accounts Management
# ==============================================================================
@router.get("/users", response_model=list[StaffUserAdminOut])
def list_staff_users(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> list[StaffUserAdminOut]:
    query = select(User).order_by(User.role, User.name)
    if current_user.role != UserRole.SUPER_ADMIN:
        query = query.where(User.branch_id == current_user.branch_id)
    users = db.scalars(query).all()
    return [StaffUserAdminOut.model_validate(u) for u in users]


@router.post("/users", response_model=StaffUserAdminOut, status_code=status.HTTP_201_CREATED)
def create_staff_user(
    payload: StaffUserCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> StaffUserAdminOut:
    email_lower = payload.email.lower()
    if db.scalar(select(User.id).where(User.email == email_lower)) is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="A staff account with this email already exists."
        )

    # Prevent privilege escalation: branch managers can only create cashier/kitchen in their own branch
    if current_user.role == UserRole.BRANCH_MANAGER:
        if payload.role not in (UserRole.CASHIER, UserRole.KITCHEN):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Branch managers can only create cashier or kitchen accounts.",
            )
        target_branch_id = current_user.branch_id
    else:
        if payload.role == UserRole.SUPER_ADMIN:
            target_branch_id = None
        else:
            if payload.branch_id is None:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="branch_id is required for non-super_admin roles.",
                )
            target_branch_id = payload.branch_id

    user = User(
        name=payload.name.strip(),
        email=email_lower,
        phone=payload.phone.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        branch_id=target_branch_id,
        is_active=True,
    )
    db.add(user)
    db.flush()
    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=target_branch_id,
            action="staff_user_created",
            entity_type="user",
            entity_id=str(user.id),
            metadata_json={"email": user.email, "role": user.role.value},
        )
    )
    db.commit()
    db.refresh(user)
    return StaffUserAdminOut.model_validate(user)


@router.patch("/users/{user_id}", response_model=StaffUserAdminOut)
def update_staff_user(
    user_id: UUID,
    payload: StaffUserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SUPER_ADMIN, UserRole.BRANCH_MANAGER)),
) -> StaffUserAdminOut:
    user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Staff user not found.")

    if current_user.role == UserRole.BRANCH_MANAGER:
        if user.branch_id != current_user.branch_id or user.role in (
            UserRole.SUPER_ADMIN,
            UserRole.BRANCH_MANAGER,
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Branch managers can only manage cashier and kitchen staff in their own branch.",
            )

    updates = payload.model_dump(exclude_unset=True)
    if "name" in updates and updates["name"]:
        user.name = updates["name"].strip()
    if "phone" in updates and updates["phone"]:
        user.phone = updates["phone"].strip()
    if "password" in updates and updates["password"]:
        user.password_hash = hash_password(updates["password"])
    if "is_active" in updates:
        user.is_active = updates["is_active"]

    db.add(
        AuditLog(
            actor_id=current_user.id,
            branch_id=user.branch_id,
            action="staff_user_updated",
            entity_type="user",
            entity_id=str(user.id),
            metadata_json={"fields": [k for k in updates.keys() if k != "password"]},
        )
    )
    db.commit()
    db.refresh(user)
    return StaffUserAdminOut.model_validate(user)
