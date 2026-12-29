from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

import app.models  # noqa: F401
from app.core.database import Base
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.main import app


def test_health_endpoint() -> None:
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_all_tables_registered_and_creatable() -> None:
    engine = create_engine("sqlite+pysqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    table_names = set(inspect(engine).get_table_names())
    expected_tables = {
        "branches",
        "delivery_zones",
        "users",
        "menu_items",
        "branch_menu_stock",
        "modifiers",
        "orders",
        "order_items",
        "catering_invoices",
        "whatsapp_logs",
        "audit_logs",
        "raw_materials",
        "branch_raw_material_stock",
        "menu_item_recipes",
        "inventory_movements",
    }
    assert expected_tables.issubset(table_names)


def test_password_and_jwt_helpers() -> None:
    hashed = hash_password("SecretPass123!")
    assert hashed != "SecretPass123!"
    assert verify_password("SecretPass123!", hashed) is True
    assert verify_password("WrongPass", hashed) is False

    token = create_access_token("user-123", {"role": "cashier"})
    payload = decode_access_token(token)
    assert payload["sub"] == "user-123"
    assert payload["role"] == "cashier"
