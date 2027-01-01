"""Idempotent development seed script for Meenah Shawarma.

Run from backend/:
    python -m scripts.seed
"""

import os
import sys
from decimal import Decimal
from pathlib import Path

# Ensure backend/ is on sys.path when executed directly
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from sqlalchemy import select  # noqa: E402

from app.core.database import SessionLocal  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models import (  # noqa: E402
    Branch,
    BranchMenuStock,
    BranchRawMaterialStock,
    DeliveryZone,
    MenuItem,
    MenuItemRecipe,
    Modifier,
    ModifierSelectionType,
    RawMaterial,
    User,
    UserRole,
)


def seed() -> None:
    default_password = os.getenv("SEED_STAFF_PASSWORD", "ChangeMe123!")

    with SessionLocal() as db:
        # 1. Seed Kano & Zaria branches
        branch = db.scalar(select(Branch).where(Branch.slug == "kano-main"))
        if branch is None:
            branch = Branch(
                name="Meenah Shawarma - Kano Main",
                state="Kano",
                slug="kano-main",
                address="Tarauni, Kano State",
                phone="+2348000000000",
                bank_name="GTBank (Update in Admin)",
                account_number="0000000000",
                account_name="Meenah Shawarma Kano",
                opening_hours_json={
                    "mon_sat": "10:00-22:00",
                    "sun": "12:00-22:00",
                },
                is_active=True,
            )
            db.add(branch)
            db.flush()
            print("Created branch: kano-main")
        else:
            print("Branch already exists: kano-main")

        zaria_branch = db.scalar(select(Branch).where(Branch.slug == "zaria-main"))
        if zaria_branch is None:
            zaria_branch = Branch(
                name="Meenah Shawarma - Zaria",
                state="Kaduna (Zaria)",
                slug="zaria-main",
                address="Sokoto Road, Samaru / GRA Junction, Zaria",
                phone="+2348000000010",
                bank_name="Zenith Bank (Update in Admin)",
                account_number="0000000001",
                account_name="Meenah Shawarma Zaria",
                opening_hours_json={
                    "mon_sat": "10:00-22:30",
                    "sun": "12:00-22:30",
                },
                is_active=True,
            )
            db.add(zaria_branch)
            db.flush()
            print("Created branch: zaria-main")
        else:
            print("Branch already exists: zaria-main")

        # 2. Seed sample delivery zones for Kano & Zaria (update with exact location/price sheet)
        zones_by_branch = [
            (
                branch,
                [
                    ("Tarauni", Decimal("1000.00")),
                    ("Nasarawa GRA", Decimal("1200.00")),
                    ("Zoo Road", Decimal("1200.00")),
                    ("Hotoro", Decimal("1500.00")),
                    ("Sabon Gari", Decimal("1500.00")),
                    ("BUK Old Site", Decimal("1800.00")),
                ],
            ),
            (
                zaria_branch,
                [
                    ("Samaru / ABU Main Campus", Decimal("1000.00")),
                    ("GRA Zaria", Decimal("1200.00")),
                    ("Sabon Gari / PZ", Decimal("1200.00")),
                    ("Hanwa / Kwangila", Decimal("1500.00")),
                    ("Tudun Wada / ABU Kongo", Decimal("1500.00")),
                ],
            ),
        ]
        for target_branch, sample_zones in zones_by_branch:
            for zone_name, fee in sample_zones:
                existing_zone = db.scalar(
                    select(DeliveryZone).where(
                        DeliveryZone.branch_id == target_branch.id,
                        DeliveryZone.name == zone_name,
                    )
                )
                if existing_zone is None:
                    db.add(
                        DeliveryZone(
                            branch_id=target_branch.id, name=zone_name, fee=fee, is_active=True
                        )
                    )

        # 3. Seed sample menu items
        sample_items = [
            (
                "Shawarma",
                "Classic Beef Shawarma",
                "Spiced grilled beef wrap with creamy garlic sauce.",
                Decimal("3500.00"),
                "/images/classic-shawarma.jpg",
            ),
            (
                "Shawarma",
                "Classic Chicken Shawarma",
                "Tender grilled chicken wrap with fresh veggies.",
                Decimal("3500.00"),
                "/images/classic-shawarma.jpg",
            ),
            (
                "Shawarma",
                "Jumbo Mixed Shawarma",
                "Loaded beef & chicken wrap with double sausage.",
                Decimal("5000.00"),
                "/images/hero-shawarma.jpg",
            ),
            (
                "Sides",
                "Loaded Shawarma Fries",
                "Crispy fries topped with shawarma strips & sauce.",
                Decimal("3000.00"),
                "/images/loaded-fries.jpg",
            ),
            (
                "Drinks",
                "Chilled Zobo (500ml)",
                "House-brewed spiced hibiscus drink.",
                Decimal("1000.00"),
                "/images/chilled-zobo.jpg",
            ),
            (
                "Drinks",
                "Bottled Water (75cl)",
                "Chilled table water.",
                Decimal("400.00"),
                "/images/chilled-zobo.jpg",
            ),
        ]
        menu_items: list[MenuItem] = []
        for category, name, description, price, image_url in sample_items:
            item = db.scalar(select(MenuItem).where(MenuItem.name == name))
            if item is None:
                item = MenuItem(
                    category=category,
                    name=name,
                    description=description,
                    base_price=price,
                    image_url=image_url,
                    is_active=True,
                )
                db.add(item)
                db.flush()
            elif not item.image_url:
                item.image_url = image_url
            menu_items.append(item)

        # 4. Ensure BranchMenuStock rows exist for both Kano & Zaria
        for target_branch in (branch, zaria_branch):
            for item in menu_items:
                stock = db.scalar(
                    select(BranchMenuStock).where(
                        BranchMenuStock.branch_id == target_branch.id,
                        BranchMenuStock.menu_item_id == item.id,
                    )
                )
                if stock is None:
                    db.add(
                        BranchMenuStock(
                            branch_id=target_branch.id,
                            menu_item_id=item.id,
                            is_available=True,
                        )
                    )

        # 5. Seed category-scoped modifiers
        sample_modifiers = [
            ("Add-ons", "Extra Sausage", Decimal("500.00"), "Shawarma", ModifierSelectionType.MULTIPLE),
            ("Add-ons", "Extra Cheese", Decimal("700.00"), "Shawarma", ModifierSelectionType.MULTIPLE),
            ("Add-ons", "Extra Beef/Chicken", Decimal("1200.00"), "Shawarma", ModifierSelectionType.MULTIPLE),
            ("Spice Level", "Mild", Decimal("0.00"), "Shawarma", ModifierSelectionType.SINGLE),
            ("Spice Level", "Spicy", Decimal("0.00"), "Shawarma", ModifierSelectionType.SINGLE),
            ("Spice Level", "Extra Spicy", Decimal("0.00"), "Shawarma", ModifierSelectionType.SINGLE),
        ]
        for group_name, name, price, category, selection_type in sample_modifiers:
            mod = db.scalar(
                select(Modifier).where(
                    Modifier.group_name == group_name,
                    Modifier.name == name,
                )
            )
            if mod is None:
                db.add(
                    Modifier(
                        group_name=group_name,
                        name=name,
                        price=price,
                        applicable_category=category,
                        selection_type=selection_type,
                        is_active=True,
                    )
                )

        # 6. Seed default staff accounts (rotate passwords in production)
        staff_accounts = [
            ("Meenah Admin", "admin@meenah.ng", "+2348000000001", UserRole.SUPER_ADMIN, None),
            ("Kano Manager", "manager.kano@meenah.ng", "+2348000000002", UserRole.BRANCH_MANAGER, branch.id),
            ("Kano Cashier", "cashier.kano@meenah.ng", "+2348000000003", UserRole.CASHIER, branch.id),
            ("Kano Kitchen", "kitchen.kano@meenah.ng", "+2348000000004", UserRole.KITCHEN, branch.id),
            ("Zaria Manager", "manager.zaria@meenah.ng", "+2348000000005", UserRole.BRANCH_MANAGER, zaria_branch.id),
            ("Zaria Cashier", "cashier.zaria@meenah.ng", "+2348000000006", UserRole.CASHIER, zaria_branch.id),
            ("Zaria Kitchen", "kitchen.zaria@meenah.ng", "+2348000000007", UserRole.KITCHEN, zaria_branch.id),
        ]
        pw_hash = hash_password(default_password)
        for name, email, phone, role, branch_id in staff_accounts:
            existing_user = db.scalar(select(User).where(User.email == email))
            if existing_user is None:
                db.add(
                    User(
                        name=name,
                        email=email,
                        phone=phone,
                        password_hash=pw_hash,
                        role=role,
                        branch_id=branch_id,
                        is_active=True,
                    )
                )

        # 7. Seed sample raw materials & recipe links for Kano Main
        raw_material_defs = [
            ("Shawarma Pita Bread", "Bakery", "pcs", Decimal("150.000"), Decimal("30.000"), Decimal("250.00")),
            ("Marinated Beef", "Proteins", "kg", Decimal("25.000"), Decimal("5.000"), Decimal("6500.00")),
            ("Marinated Chicken", "Proteins", "kg", Decimal("30.000"), Decimal("6.000"), Decimal("5200.00")),
            ("Jumbo Sausages", "Proteins", "pcs", Decimal("120.000"), Decimal("25.000"), Decimal("300.00")),
            ("Garlic Cream Sauce", "Sauces", "litres", Decimal("12.000"), Decimal("2.500"), Decimal("3500.00")),
            ("Cheddar Cheese Slices", "Dairy", "pcs", Decimal("80.000"), Decimal("20.000"), Decimal("250.00")),
            ("Wrapper Foil & Kraft Paper", "Packaging", "pcs", Decimal("300.000"), Decimal("50.000"), Decimal("80.00")),
            ("Zobo Bottles (500ml)", "Packaging", "pcs", Decimal("100.000"), Decimal("20.000"), Decimal("120.00")),
        ]
        raw_map: dict[str, RawMaterial] = {}
        for name, category, unit, qty, reorder, cost in raw_material_defs:
            rm = db.scalar(select(RawMaterial).where(RawMaterial.name == name))
            if rm is None:
                rm = RawMaterial(name=name, category=category, unit=unit, is_active=True)
                db.add(rm)
                db.flush()
            raw_map[name] = rm

            for target_branch in (branch, zaria_branch):
                stock = db.scalar(
                    select(BranchRawMaterialStock).where(
                        BranchRawMaterialStock.branch_id == target_branch.id,
                        BranchRawMaterialStock.raw_material_id == rm.id,
                    )
                )
                if stock is None:
                    db.add(
                        BranchRawMaterialStock(
                            branch_id=target_branch.id,
                            raw_material_id=rm.id,
                            current_qty=qty,
                            reorder_level=reorder,
                            unit_cost=cost,
                        )
                    )

        # Link Classic Beef Shawarma to bread + beef + foil recipe
        beef_item = next((m for m in menu_items if m.name == "Classic Beef Shawarma"), None)
        if beef_item is not None:
            for rm_name, req_qty in [
                ("Shawarma Pita Bread", Decimal("1.000")),
                ("Marinated Beef", Decimal("0.180")),
                ("Wrapper Foil & Kraft Paper", Decimal("1.000")),
            ]:
                rm = raw_map[rm_name]
                existing_recipe = db.scalar(
                    select(MenuItemRecipe).where(
                        MenuItemRecipe.menu_item_id == beef_item.id,
                        MenuItemRecipe.raw_material_id == rm.id,
                    )
                )
                if existing_recipe is None:
                    db.add(
                        MenuItemRecipe(
                            menu_item_id=beef_item.id,
                            raw_material_id=rm.id,
                            quantity_required=req_qty,
                        )
                    )

        db.commit()
        print("Seed completed successfully.")
        if default_password == "ChangeMe123!":
            print("WARNING: Dev seed password is 'ChangeMe123!'. Override via SEED_STAFF_PASSWORD and rotate before production.")


if __name__ == "__main__":
    seed()
