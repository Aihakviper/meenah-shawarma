from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models import (
    AuditLog,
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


@pytest.fixture()
def api_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSessionLocal = sessionmaker(
        bind=engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr(settings, "LOCAL_UPLOAD_DIR", str(tmp_path / "uploads"))
    app.dependency_overrides[get_db] = override_get_db

    with TestingSessionLocal() as db:
        kano = Branch(
            name="Meenah Kano Main",
            state="Kano",
            slug="kano-main",
            address="Tarauni, Kano",
            phone="+2348000000000",
            bank_name="GTBank",
            account_number="0248195620",
            account_name="MEENAH SHAWARMA KANO",
            opening_hours_json={"daily": "10:00-22:00"},
        )
        zaria = Branch(
            name="Meenah Zaria Samaru",
            state="Kaduna (Zaria)",
            slug="zaria-main",
            address="Samaru, Zaria",
            phone="+2348000000009",
            bank_name="Zenith Bank",
            account_number="1220489134",
            account_name="MEENAH SHAWARMA ZARIA",
            opening_hours_json={"daily": "10:00-22:00"},
        )
        db.add_all([kano, zaria])
        db.flush()

        zone_tarauni = DeliveryZone(branch_id=kano.id, name="Tarauni", fee=Decimal("1000.00"))
        zone_samaru = DeliveryZone(branch_id=zaria.id, name="Samaru", fee=Decimal("1000.00"))
        db.add_all([zone_tarauni, zone_samaru])

        shawarma = MenuItem(
            category="Shawarma",
            name="Classic Beef Shawarma",
            description="Grilled beef wrap",
            base_price=Decimal("3500.00"),
        )
        zobo = MenuItem(
            category="Drinks",
            name="Chilled Zobo",
            description="Spiced hibiscus drink",
            base_price=Decimal("1000.00"),
        )
        db.add_all([shawarma, zobo])
        db.flush()

        db.add_all(
            [
                BranchMenuStock(branch_id=kano.id, menu_item_id=shawarma.id, is_available=True),
                BranchMenuStock(branch_id=kano.id, menu_item_id=zobo.id, is_available=True),
            ]
        )

        mod_cheese = Modifier(
            group_name="Add-ons",
            name="Extra Cheese",
            price=Decimal("700.00"),
            applicable_category="Shawarma",
            selection_type=ModifierSelectionType.MULTIPLE,
        )
        mod_mild = Modifier(
            group_name="Spice",
            name="Mild",
            price=Decimal("0.00"),
            applicable_category="Shawarma",
            selection_type=ModifierSelectionType.SINGLE,
        )
        mod_hot = Modifier(
            group_name="Spice",
            name="Hot",
            price=Decimal("0.00"),
            applicable_category="Shawarma",
            selection_type=ModifierSelectionType.SINGLE,
        )
        db.add_all([mod_cheese, mod_mild, mod_hot])

        # Raw materials & recipe for Classic Beef Shawarma
        pita = RawMaterial(name="Shawarma Pita Bread", category="Bakery", unit="pcs")
        beef = RawMaterial(name="Marinated Beef", category="Proteins", unit="kg")
        db.add_all([pita, beef])
        db.flush()

        # Set pita stock close to reorder level so approving a 2x order triggers a low-stock alert
        db.add_all(
            [
                BranchRawMaterialStock(
                    branch_id=kano.id,
                    raw_material_id=pita.id,
                    current_qty=Decimal("11.000"),
                    reorder_level=Decimal("10.000"),
                    unit_cost=Decimal("250.00"),
                ),
                BranchRawMaterialStock(
                    branch_id=kano.id,
                    raw_material_id=beef.id,
                    current_qty=Decimal("5.000"),
                    reorder_level=Decimal("1.000"),
                    unit_cost=Decimal("6500.00"),
                ),
                MenuItemRecipe(
                    menu_item_id=shawarma.id,
                    raw_material_id=pita.id,
                    quantity_required=Decimal("1.000"),
                ),
                MenuItemRecipe(
                    menu_item_id=shawarma.id,
                    raw_material_id=beef.id,
                    quantity_required=Decimal("0.200"),
                ),
            ]
        )

        pw = hash_password("TestPass123!")
        db.add_all(
            [
                User(
                    name="Super Admin",
                    email="admin@meenah.ng",
                    phone="08000000001",
                    password_hash=pw,
                    role=UserRole.SUPER_ADMIN,
                    branch_id=None,
                ),
                User(
                    name="Kano Manager",
                    email="manager.kano@meenah.ng",
                    phone="08000000002",
                    password_hash=pw,
                    role=UserRole.BRANCH_MANAGER,
                    branch_id=kano.id,
                ),
                User(
                    name="Kano Cashier",
                    email="cashier.kano@meenah.ng",
                    phone="08000000003",
                    password_hash=pw,
                    role=UserRole.CASHIER,
                    branch_id=kano.id,
                ),
                User(
                    name="Kano Kitchen",
                    email="kitchen.kano@meenah.ng",
                    phone="08000000004",
                    password_hash=pw,
                    role=UserRole.KITCHEN,
                    branch_id=kano.id,
                ),
            ]
        )
        db.commit()

        data = {
            "kano_id": str(kano.id),
            "zaria_id": str(zaria.id),
            "zone_tarauni_id": str(zone_tarauni.id),
            "shawarma_id": str(shawarma.id),
            "zobo_id": str(zobo.id),
            "mod_cheese_id": str(mod_cheese.id),
            "mod_mild_id": str(mod_mild.id),
            "mod_hot_id": str(mod_hot.id),
            "pita_id": str(pita.id),
            "beef_id": str(beef.id),
            "session_factory": TestingSessionLocal,
        }

    with TestClient(app) as client:
        yield client, data

    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": "TestPass123!"})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_full_order_verification_auto_inventory_deduction_and_kitchen_flow(api_env) -> None:
    client, data = api_env

    # 1. Public branches & menu with delivery zones
    branches_resp = client.get("/api/v1/branches")
    assert branches_resp.status_code == 200
    assert len(branches_resp.json()) == 2

    menu_resp = client.get("/api/v1/branches/kano-main/menu")
    assert menu_resp.status_code == 200
    assert len(menu_resp.json()["branch"]["delivery_zones"]) == 1

    # 2. Reject invalid modifier category (Extra Cheese on Zobo)
    bad_mod = client.post(
        "/api/v1/orders",
        json={
            "branch_id": data["kano_id"],
            "customer_name": "Amina",
            "customer_phone": "08031234567",
            "fulfillment_type": "pickup",
            "items": [
                {
                    "menu_item_id": data["zobo_id"],
                    "quantity": 1,
                    "modifier_ids": [data["mod_cheese_id"]],
                }
            ],
        },
    )
    assert bad_mod.status_code == 400

    # 3. Create valid delivery order: 2x (3500 + 700) + 1000 delivery = 9400
    order_resp = client.post(
        "/api/v1/orders",
        json={
            "branch_id": data["kano_id"],
            "customer_name": "Sadiq Bello",
            "customer_phone": "08037124489",
            "fulfillment_type": "delivery",
            "delivery_zone_id": data["zone_tarauni_id"],
            "delivery_address": "No 12 Tarauni Road",
            "items": [
                {
                    "menu_item_id": data["shawarma_id"],
                    "quantity": 2,
                    "modifier_ids": [data["mod_cheese_id"], data["mod_hot_id"]],
                    "special_instructions": "Extra toasted",
                }
            ],
        },
    )
    assert order_resp.status_code == 201, order_resp.text
    order = order_resp.json()
    assert Decimal(order["subtotal"]) == Decimal("8400.00")
    assert Decimal(order["delivery_fee"]) == Decimal("1000.00")
    assert Decimal(order["total_amount"]) == Decimal("9400.00")
    assert order["customer_phone_masked"] == "0803***4489"
    order_code = order["order_code"]
    order_id = order["id"]

    # 4. Upload receipt: reject bad MIME, then accept valid JPEG
    bad_upload = client.post(
        f"/api/v1/orders/{order_code}/receipt",
        files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
    )
    assert bad_upload.status_code == 400

    good_upload = client.post(
        f"/api/v1/orders/{order_code}/receipt",
        files={"file": ("receipt.jpg", b"\xff\xd8\xff\xe0fake-jpeg-bytes", "image/jpeg")},
    )
    assert good_upload.status_code == 200
    assert good_upload.json()["status"] == "awaiting_verification"

    # 5. Kitchen should NOT see unverified orders yet
    kitchen_headers = _login(client, "kitchen.kano@meenah.ng")
    kitchen_orders_before = client.get("/api/v1/admin/orders", headers=kitchen_headers)
    assert kitchen_orders_before.status_code == 200
    assert len(kitchen_orders_before.json()) == 0

    # 6. Cashier approves transfer -> moves to PREPARING + deducts recipe raw materials + flags low stock
    cashier_headers = _login(client, "cashier.kano@meenah.ng")
    verify_resp = client.post(
        f"/api/v1/admin/orders/{order_id}/verify",
        headers=cashier_headers,
        json={"approved": True},
    )
    assert verify_resp.status_code == 200, verify_resp.text
    verify_body = verify_resp.json()
    assert verify_body["order"]["status"] == "preparing"
    assert verify_body["order"]["payment_status"] == "paid"
    # Pita dropped from 11.000 -> 9.000 (<= reorder_level 10.000) -> alert!
    assert "Shawarma Pita Bread" in verify_body["low_stock_alerts"]

    # Check inventory balances & audit log
    manager_headers = _login(client, "manager.kano@meenah.ng")
    inv_resp = client.get(
        f"/api/v1/admin/branches/{data['kano_id']}/inventory", headers=manager_headers
    )
    assert inv_resp.status_code == 200
    inv_by_name = {row["name"]: row for row in inv_resp.json()}
    assert Decimal(inv_by_name["Shawarma Pita Bread"]["current_qty"]) == Decimal("9.000")
    assert inv_by_name["Shawarma Pita Bread"]["is_low_stock"] is True
    assert Decimal(inv_by_name["Marinated Beef"]["current_qty"]) == Decimal("4.600")
    assert inv_by_name["Marinated Beef"]["is_low_stock"] is False

    # 7. Kitchen advances status: preparing -> ready -> out_for_delivery -> delivered
    for next_status in ("ready", "out_for_delivery", "delivered"):
        st_resp = client.patch(
            f"/api/v1/admin/orders/{order_id}/status",
            headers=kitchen_headers,
            json={"status": next_status},
        )
        assert st_resp.status_code == 200
        assert st_resp.json()["status"] == next_status

    # Verify audit logs recorded
    with data["session_factory"]() as db:
        actions = [a.action for a in db.scalars(select(AuditLog)).all()]
        assert "order_payment_approved" in actions
        assert actions.count("order_status_updated") == 3


def test_branch_isolation_stock_toggle_and_raw_material_inventory_movements(api_env) -> None:
    client, data = api_env
    manager_headers = _login(client, "manager.kano@meenah.ng")
    kitchen_headers = _login(client, "kitchen.kano@meenah.ng")
    admin_headers = _login(client, "admin@meenah.ng")

    # Branch isolation: Kano manager cannot read Zaria inventory or toggle Zaria stock
    forbidden_inv = client.get(
        f"/api/v1/admin/branches/{data['zaria_id']}/inventory", headers=manager_headers
    )
    assert forbidden_inv.status_code == 403

    # Super admin CAN read Zaria inventory
    ok_admin_inv = client.get(
        f"/api/v1/admin/branches/{data['zaria_id']}/inventory", headers=admin_headers
    )
    assert ok_admin_inv.status_code == 200

    # Manager adds a new raw material (Cooking Gas) to Kano branch
    create_rm = client.post(
        f"/api/v1/admin/branches/{data['kano_id']}/inventory/items",
        headers=manager_headers,
        json={
            "name": "Cooking Gas",
            "category": "Utilities",
            "unit": "kg",
            "initial_qty": "25.000",
            "reorder_level": "5.000",
            "unit_cost": "1400.00",
        },
    )
    assert create_rm.status_code == 201, create_rm.text
    gas_id = create_rm.json()["raw_material_id"]

    # Kitchen can record daily usage, but CANNOT record restock
    kitchen_restock = client.post(
        f"/api/v1/admin/branches/{data['kano_id']}/inventory/{gas_id}/movements",
        headers=kitchen_headers,
        json={"movement_type": "restock", "quantity": "10.000"},
    )
    assert kitchen_restock.status_code == 403

    kitchen_usage = client.post(
        f"/api/v1/admin/branches/{data['kano_id']}/inventory/{gas_id}/movements",
        headers=kitchen_headers,
        json={"movement_type": "usage", "quantity": "4.500", "note": "Evening shift grill"},
    )
    assert kitchen_usage.status_code == 201
    assert Decimal(kitchen_usage.json()["balance_after"]) == Decimal("20.500")

    # Manager restocks pita bread
    restock = client.post(
        f"/api/v1/admin/branches/{data['kano_id']}/inventory/{data['pita_id']}/movements",
        headers=manager_headers,
        json={
            "movement_type": "restock",
            "quantity": "100.000",
            "unit_cost": "260.00",
            "note": "Bakery morning delivery",
        },
    )
    assert restock.status_code == 201
    assert Decimal(restock.json()["balance_after"]) == Decimal("111.000")

    # Ledger shows movements
    ledger = client.get(
        f"/api/v1/admin/branches/{data['kano_id']}/inventory/movements",
        headers=manager_headers,
    )
    assert ledger.status_code == 200
    assert len(ledger.json()) >= 3

    # Kitchen marks Classic Beef Shawarma as Sold Out -> ordering it returns 409 Conflict
    toggle = client.patch(
        f"/api/v1/admin/branches/{data['kano_id']}/stock/{data['shawarma_id']}",
        headers=kitchen_headers,
        json={"is_available": False},
    )
    assert toggle.status_code == 200

    sold_out_order = client.post(
        "/api/v1/orders",
        json={
            "branch_id": data["kano_id"],
            "customer_name": "Musa",
            "customer_phone": "08090001111",
            "fulfillment_type": "pickup",
            "items": [{"menu_item_id": data["shawarma_id"], "quantity": 1}],
        },
    )
    assert sold_out_order.status_code == 409
