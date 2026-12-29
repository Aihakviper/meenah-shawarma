import hashlib
import hmac
import json
from decimal import Decimal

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
from app.models import (
    Branch,
    BranchMenuStock,
    DeliveryZone,
    MenuItem,
    Modifier,
    ModifierSelectionType,
    Order,
    User,
    UserRole,
    WhatsAppLog,
)
from app.services import whatsapp_workflow


@pytest.fixture()
def wa_env(monkeypatch: pytest.MonkeyPatch):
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

    monkeypatch.setattr(whatsapp_workflow, "SessionLocal", TestingSessionLocal)
    monkeypatch.setattr(settings, "WHATSAPP_VERIFY_TOKEN", "meenah-verify-secret")
    monkeypatch.setattr(settings, "WHATSAPP_APP_SECRET", "meta-app-secret-123")
    monkeypatch.setattr(settings, "AI_API_KEY", "")  # force deterministic extractor in tests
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
            account_name="MEENAH SHAWARMA VENTURES",
            opening_hours_json={"daily": "10:00-22:00"},
        )
        db.add(kano)
        db.flush()

        zone_tarauni = DeliveryZone(branch_id=kano.id, name="Tarauni", fee=Decimal("1000.00"))
        db.add(zone_tarauni)

        beef = MenuItem(
            category="Shawarma",
            name="Classic Beef Shawarma",
            description="Beef wrap",
            base_price=Decimal("3500.00"),
        )
        zobo = MenuItem(
            category="Drinks",
            name="Chilled Zobo (500ml)",
            description="Spiced hibiscus drink",
            base_price=Decimal("1000.00"),
        )
        db.add_all([beef, zobo])
        db.flush()

        db.add_all(
            [
                BranchMenuStock(branch_id=kano.id, menu_item_id=beef.id, is_available=True),
                BranchMenuStock(branch_id=kano.id, menu_item_id=zobo.id, is_available=True),
                Modifier(
                    group_name="Add-ons",
                    name="Extra Cheese",
                    price=Decimal("700.00"),
                    applicable_category="Shawarma",
                    selection_type=ModifierSelectionType.MULTIPLE,
                ),
                User(
                    name="Kano Manager",
                    email="manager.kano@meenah.ng",
                    phone="08000000002",
                    password_hash=hash_password("TestPass123!"),
                    role=UserRole.BRANCH_MANAGER,
                    branch_id=kano.id,
                ),
            ]
        )
        db.commit()
        data = {
            "kano_id": str(kano.id),
            "zone_tarauni_id": str(zone_tarauni.id),
            "session_factory": TestingSessionLocal,
        }

    with TestClient(app) as client:
        yield client, data

    app.dependency_overrides.clear()


def _sign(body_bytes: bytes) -> str:
    return "sha256=" + hmac.new(b"meta-app-secret-123", body_bytes, hashlib.sha256).hexdigest()


def _login_manager(client: TestClient) -> dict[str, str]:
    resp = client.post(
        "/api/v1/auth/login",
        json={"email": "manager.kano@meenah.ng", "password": "TestPass123!"},
    )
    assert resp.status_code == 200
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


def test_meta_webhook_verification_hmac_and_wamid_deduplication(wa_env) -> None:
    client, data = wa_env

    # 1. Handshake verification
    bad_hs = client.get(
        "/api/v1/webhooks/whatsapp",
        params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "12345"},
    )
    assert bad_hs.status_code == 403

    ok_hs = client.get(
        "/api/v1/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "meenah-verify-secret",
            "hub.challenge": "challenge-999",
        },
    )
    assert ok_hs.status_code == 200
    assert ok_hs.text == "challenge-999"

    # 2. POST webhook with invalid signature rejected
    webhook_payload = {
        "entry": [
            {
                "changes": [
                    {
                        "value": {
                            "messages": [
                                {
                                    "id": "wamid.HBgLMjM0ODAwMDAwMDAx",
                                    "from": "2348093217741",
                                    "type": "text",
                                    "text": {
                                        "body": "Salam pls send 2 classic beef shawarma with extra cheese and 1 chilled zobo to Tarauni near NNPC"
                                    },
                                }
                            ]
                        }
                    }
                ]
            }
        ]
    }
    raw_bytes = json.dumps(webhook_payload).encode("utf-8")

    bad_sig = client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw_bytes,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": "sha256=deadbeef"},
    )
    assert bad_sig.status_code == 403

    # 3. Valid signature ingests, processes in background, and creates DRAFT order
    ok_post = client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw_bytes,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": _sign(raw_bytes)},
    )
    assert ok_post.status_code == 200
    assert ok_post.json() == {"status": "received", "queued": 1, "deduplicated": 0}

    # 4. Duplicate Meta retry with same wamid is safely deduplicated
    dup_post = client.post(
        "/api/v1/webhooks/whatsapp",
        content=raw_bytes,
        headers={"Content-Type": "application/json", "X-Hub-Signature-256": _sign(raw_bytes)},
    )
    assert dup_post.status_code == 200
    assert dup_post.json() == {"status": "received", "queued": 0, "deduplicated": 1}

    # Verify exactly 1 DRAFT order created with exact server-calculated NGN total:
    # 2 * (3500 + 700) + 1000 zobo + 1000 Tarauni delivery = 10400.00
    with data["session_factory"]() as db:
        orders = db.scalars(select(Order)).all()
        assert len(orders) == 1
        draft = orders[0]
        assert draft.status.value == "draft"
        assert Decimal(draft.subtotal) == Decimal("9400.00")
        assert Decimal(draft.delivery_fee) == Decimal("1000.00")
        assert Decimal(draft.total_amount) == Decimal("10400.00")
        order_code = draft.order_code

    # 5. Customer opens /o/{code} and confirms draft -> moves to AWAITING_TRANSFER
    confirm = client.patch(
        f"/api/v1/orders/{order_code}/confirm",
        json={
            "customer_name": "Halima Abdullahi",
            "customer_phone": "08093217741",
            "fulfillment_type": "delivery",
            "delivery_zone_id": data["zone_tarauni_id"],
            "delivery_address": "Tarauni near NNPC Filling Station",
        },
    )
    assert confirm.status_code == 200, confirm.text
    assert confirm.json()["status"] == "awaiting_transfer"
    assert Decimal(confirm.json()["total_amount"]) == Decimal("10400.00")


def test_triage_rules_bulk_catering_and_human_review_resolution(wa_env) -> None:
    client, _ = wa_env
    headers = _login_manager(client)

    # 1. Greeting ignored without creating an order
    greet = client.post(
        "/api/v1/admin/whatsapp/simulate",
        headers=headers,
        json={"sender_phone": "2348011111111", "message": "Hi"},
    )
    assert greet.status_code == 200
    assert greet.json()["log"]["triage_result"] == "IGNORE_GREETING"
    assert greet.json()["draft_order_code"] is None

    # 2. Complaint routed straight to human review
    complaint = client.post(
        "/api/v1/admin/whatsapp/simulate",
        headers=headers,
        json={"sender_phone": "2348022222222", "message": "My shawarma arrived cold and late"},
    )
    assert complaint.status_code == 200
    assert complaint.json()["log"]["triage_result"] == "HUMAN_HANDOFF"
    assert complaint.json()["log"]["needs_human_review"] is True

    # 3. Bulk catering flagged for manager follow-up
    catering = client.post(
        "/api/v1/admin/whatsapp/simulate",
        headers=headers,
        json={
            "sender_phone": "2348033333333",
            "message": "We need 150 mini shawarma packs for a wedding catering event in Kano",
        },
    )
    assert catering.status_code == 200
    assert catering.json()["log"]["triage_result"] == "AI_BULK_CATERING"
    assert catering.json()["log"]["needs_human_review"] is True
    catering_log_id = catering.json()["log"]["id"]

    # 4. Human review inbox returns the 2 flagged items, and resolving clears one
    inbox = client.get(
        "/api/v1/admin/whatsapp/review",
        headers=headers,
        params={"needs_human_review": "true"},
    )
    assert inbox.status_code == 200
    assert len(inbox.json()) == 2

    resolved = client.patch(
        f"/api/v1/admin/whatsapp/logs/{catering_log_id}/resolve",
        headers=headers,
    )
    assert resolved.status_code == 200
    assert resolved.json()["needs_human_review"] is False

    inbox_after = client.get(
        "/api/v1/admin/whatsapp/review",
        headers=headers,
        params={"needs_human_review": "true"},
    )
    assert len(inbox_after.json()) == 1
