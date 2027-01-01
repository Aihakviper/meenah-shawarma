from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # noqa: F401
from app.core.config import settings
from app.core.database import Base, get_db
from app.core.security import hash_password
from app.main import app
from app.models import AuditLog, Branch, User, UserRole


@pytest.fixture()
def catering_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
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
            address="No. 14 Maiduguri Road, Tarauni, Kano",
            phone="+2348094421800",
            bank_name="GTBank",
            account_number="0248195620",
            account_name="MEENAH SHAWARMA VENTURES",
            opening_hours_json={"daily": "10:00-22:00"},
        )
        zaria = Branch(
            name="Meenah Zaria Samaru",
            state="Kaduna (Zaria)",
            slug="zaria-main",
            address="Samaru, Zaria",
            phone="+2348094421802",
            bank_name="Zenith Bank",
            account_number="1220489134",
            account_name="MEENAH SHAWARMA ZARIA",
            opening_hours_json={"daily": "10:00-22:00"},
        )
        db.add_all([kano, zaria])
        db.flush()

        pw = hash_password("TestPass123!")
        db.add_all(
            [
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
            "session_factory": TestingSessionLocal,
        }

    with TestClient(app) as client:
        yield client, data

    app.dependency_overrides.clear()


def _login(client: TestClient, email: str) -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": "TestPass123!"})
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_catering_invoice_create_pdf_and_payment_lifecycle(catering_env) -> None:
    client, data = catering_env
    manager_headers = _login(client, "manager.kano@meenah.ng")
    cashier_headers = _login(client, "cashier.kano@meenah.ng")
    kitchen_headers = _login(client, "kitchen.kano@meenah.ng")

    payload = {
        "client_name": "Dr. Sadiq & Aisha Wedding",
        "client_phone": "+2348034119920",
        "event_date": "2027-01-16",
        "event_location": "Meena Event Centre, Lodge Road, Kano",
        "discount": "15000.00",
        "deposit_percent": 50,
        "line_items": [
            {"description": "Chicken Shawarma Mini Packs", "quantity": 150, "unit_price": "1400.00"},
            {"description": "Beef Shawarma Mini Packs", "quantity": 50, "unit_price": "1500.00"},
            {"description": "Chilled Zobo Bottles (350ml)", "quantity": 100, "unit_price": "550.00"},
        ],
    }

    # Kitchen role cannot create catering invoices
    forbidden_role = client.post("/api/v1/admin/catering/invoices", headers=kitchen_headers, json=payload)
    assert forbidden_role.status_code == 403

    # Kano manager cannot create invoice for Zaria branch
    forbidden_branch = client.post(
        "/api/v1/admin/catering/invoices",
        headers=manager_headers,
        json={**payload, "branch_id": data["zaria_id"]},
    )
    assert forbidden_branch.status_code == 403

    # Create Kano invoice: subtotal = 210,000 + 75,000 + 55,000 = 340,000; -15,000 = 325,000; 50% deposit = 162,500
    created = client.post("/api/v1/admin/catering/invoices", headers=manager_headers, json=payload)
    assert created.status_code == 201, created.text
    inv = created.json()
    assert inv["invoice_number"].startswith("INV-MS-")
    assert Decimal(inv["subtotal"]) == Decimal("340000.00")
    assert Decimal(inv["total_amount"]) == Decimal("325000.00")
    assert Decimal(inv["deposit_required"]) == Decimal("162500.00")
    assert Decimal(inv["balance_due"]) == Decimal("325000.00")
    assert inv["status"] == "draft"
    assert inv["pdf_url"].endswith(".pdf")

    # Public invoice fetch & PDF binary stream
    pub = client.get(f"/api/v1/catering/invoices/{inv['invoice_number']}")
    assert pub.status_code == 200
    assert pub.json()["bank_name"] == "GTBank"

    pdf_resp = client.get(f"/api/v1/catering/invoices/{inv['invoice_number']}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF-")
    assert len(pdf_resp.content) > 1000

    # Cashier records 50% deposit payment -> status becomes DEPOSIT_PAID
    dep = client.patch(
        f"/api/v1/admin/catering/invoices/{inv['id']}/payment",
        headers=cashier_headers,
        json={"payment_amount": "162500.00"},
    )
    assert dep.status_code == 200
    assert dep.json()["status"] == "deposit_paid"
    assert Decimal(dep.json()["balance_due"]) == Decimal("162500.00")

    # Manager records remaining balance -> status becomes FULLY_PAID & balance 0
    final_pay = client.patch(
        f"/api/v1/admin/catering/invoices/{inv['id']}/payment",
        headers=manager_headers,
        json={"payment_amount": "162500.00"},
    )
    assert final_pay.status_code == 200
    assert final_pay.json()["status"] == "fully_paid"
    assert Decimal(final_pay.json()["balance_due"]) == Decimal("0.00")

    # Verify audit logs recorded
    with data["session_factory"]() as db:
        actions = [a.action for a in db.scalars(select(AuditLog)).all()]
        assert "catering_invoice_created" in actions
        assert actions.count("catering_invoice_payment_recorded") == 2
