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
    DeliveryZone,
    MenuItem,
    Modifier,
    ModifierSelectionType,
    User,
    UserRole,
)


def seed() -> None:
    default_password = os.getenv("SEED_STAFF_PASSWORD", "ChangeMe123!")

    with SessionLocal() as db:
        # 1. Seed primary Kano branch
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

        # 2. Seed sample delivery zones (replace with exact location/price sheet)
        sample_zones = [
            ("Tarauni", Decimal("1000.00")),
            ("Nasarawa GRA", Decimal("1200.00")),
            ("Zoo Road", Decimal("1200.00")),
            ("Hotoro", Decimal("1500.00")),
            ("Sabon Gari", Decimal("1500.00")),
            ("BUK Old Site", Decimal("1800.00")),
        ]
        for zone_name, fee in sample_zones:
            existing_zone = db.scalar(
                select(DeliveryZone).where(
                    DeliveryZone.branch_id == branch.id,
                    DeliveryZone.name == zone_name,
                )
            )
            if existing_zone is None:
                db.add(DeliveryZone(branch_id=branch.id, name=zone_name, fee=fee, is_active=True))

        # 3. Seed sample menu items
        sample_items = [
            ("Shawarma", "Classic Beef Shawarma", "Spiced grilled beef wrap with creamy garlic sauce.", Decimal("3500.00")),
            ("Shawarma", "Classic Chicken Shawarma", "Tender grilled chicken wrap with fresh veggies.", Decimal("3500.00")),
            ("Shawarma", "Jumbo Mixed Shawarma", "Loaded beef & chicken wrap with double sausage.", Decimal("5000.00")),
            ("Sides", "Loaded Shawarma Fries", "Crispy fries topped with shawarma strips & sauce.", Decimal("3000.00")),
            ("Drinks", "Chilled Zobo (500ml)", "House-brewed spiced hibiscus drink.", Decimal("1000.00")),
            ("Drinks", "Bottled Water (75cl)", "Chilled table water.", Decimal("400.00")),
        ]
        menu_items: list[MenuItem] = []
        for category, name, description, price in sample_items:
            item = db.scalar(select(MenuItem).where(MenuItem.name == name))
            if item is None:
                item = MenuItem(
                    category=category,
                    name=name,
                    description=description,
                    base_price=price,
                    is_active=True,
                )
                db.add(item)
                db.flush()
            menu_items.append(item)

        # 4. Ensure BranchMenuStock rows exist for Kano Main
        for item in menu_items:
            stock = db.scalar(
                select(BranchMenuStock).where(
                    BranchMenuStock.branch_id == branch.id,
                    BranchMenuStock.menu_item_id == item.id,
                )
            )
            if stock is None:
                db.add(
                    BranchMenuStock(
                        branch_id=branch.id,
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

        db.commit()
        print("Seed completed successfully.")
        if default_password == "ChangeMe123!":
            print("WARNING: Dev seed password is 'ChangeMe123!'. Override via SEED_STAFF_PASSWORD and rotate before production.")


if __name__ == "__main__":
    seed()
