from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models import Branch, RawMaterial, User, UserRole


@pytest.fixture()
def admin_env():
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

    app.dependency_overrides[get_db] = override_get_db

    with TestingSessionLocal() as db:
        kano = Branch(
            name="Meenah Kano Main",
            state="Kano",
            slug="kano-main",
            address="Tarauni, Kano",
            phone="+2348094421800",
            bank_name="GTBank",
            account_number="0248195620",
            account_name="MEENAH SHAWARMA KANO",
            opening_hours_json={"daily": "10:00-22:00"},
        )
        db.add(kano)
        db.flush()

        pita = RawMaterial(name="Shawarma Pita Bread", category="Bakery", unit="pcs")
        db.add(pita)
        db.flush()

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
            ]
        )
        db.commit()
        data = {"kano_id": str(kano.id), "pita_id": str(pita.id)}

    with TestClient(app) as client:
        yield client, data

    app.dependency_overrides.clear()


def _login(client: TestClient, email: str, password: str = "TestPass123!") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_admin_branches_zones_menu_recipes_and_staff_rbac(admin_env) -> None:
    client, data = admin_env
    admin_headers = _login(client, "admin@meenah.ng")
    manager_headers = _login(client, "manager.kano@meenah.ng")

    # 1. Super admin launches Branch #2 (Zaria); branch manager is blocked (403)
    branch_payload = {
        "name": "Meenah Zaria Samaru",
        "state": "Kaduna (Zaria)",
        "slug": "zaria-main",
        "address": "Sokoto Road, Samaru / GRA Junction, Zaria",
        "phone": "+2348094421802",
        "bank_name": "Zenith Bank",
        "account_number": "1220489134",
        "account_name": "MEENAH SHAWARMA ZARIA",
    }
    assert (
        client.post("/api/v1/admin/branches", headers=manager_headers, json=branch_payload).status_code
        == 403
    )
    zaria_resp = client.post("/api/v1/admin/branches", headers=admin_headers, json=branch_payload)
    assert zaria_resp.status_code == 201, zaria_resp.text
    zaria_id = zaria_resp.json()["id"]

    # 2. Kano manager adds & updates Kano delivery zone, blocked on Zaria branch
    zone_resp = client.post(
        f"/api/v1/admin/branches/{data['kano_id']}/zones",
        headers=manager_headers,
        json={"name": "Nasarawa GRA", "fee": "1200.00"},
    )
    assert zone_resp.status_code == 201
    zone_id = zone_resp.json()["id"]

    # Duplicate zone rejected with 409
    assert (
        client.post(
            f"/api/v1/admin/branches/{data['kano_id']}/zones",
            headers=manager_headers,
            json={"name": "Nasarawa GRA", "fee": "1500.00"},
        ).status_code
        == 409
    )

    # Cross-branch zone creation blocked with 403
    assert (
        client.post(
            f"/api/v1/admin/branches/{zaria_id}/zones",
            headers=manager_headers,
            json={"name": "Samaru", "fee": "1000.00"},
        ).status_code
        == 403
    )

    # Update zone fee
    upd_zone = client.patch(
        f"/api/v1/admin/branches/{data['kano_id']}/zones/{zone_id}",
        headers=manager_headers,
        json={"fee": "1350.00"},
    )
    assert upd_zone.status_code == 200
    assert Decimal(upd_zone.json()["fee"]) == Decimal("1350.00")

    # 3. Create menu item, update price, and attach raw material recipe
    item_resp = client.post(
        "/api/v1/admin/menu-items",
        headers=manager_headers,
        json={
            "category": "Shawarma",
            "name": "Suya Special Beef Wrap",
            "description": "Double suya spiced beef",
            "base_price": "4200.00",
        },
    )
    assert item_resp.status_code == 201
    item_id = item_resp.json()["id"]

    recipe_resp = client.put(
        f"/api/v1/admin/menu-items/{item_id}/recipe",
        headers=manager_headers,
        json={"ingredients": [{"raw_material_id": data["pita_id"], "quantity_required": "1.000"}]},
    )
    assert recipe_resp.status_code == 200
    assert len(recipe_resp.json()) == 1

    menu_list = client.get("/api/v1/admin/menu-items", headers=manager_headers)
    assert menu_list.status_code == 200
    assert menu_list.json()[0]["recipe_count"] == 1

    # 4. Staff management RBAC: manager cannot create super_admin, CAN create cashier
    esc_resp = client.post(
        "/api/v1/admin/users",
        headers=manager_headers,
        json={
            "name": "Rogue Admin",
            "email": "rogue@meenah.ng",
            "phone": "08011112222",
            "password": "StrongPassword1!",
            "role": "super_admin",
        },
    )
    assert esc_resp.status_code == 403

    cashier_resp = client.post(
        "/api/v1/admin/users",
        headers=manager_headers,
        json={
            "name": "Fatima Cashier",
            "email": "fatima@meenah.ng",
            "phone": "08022223333",
            "password": "StrongPassword1!",
            "role": "cashier",
        },
    )
    assert cashier_resp.status_code == 201
    # Verify newly created cashier can immediately sign in
    _login(client, "fatima@meenah.ng", "StrongPassword1!")
