import secrets

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Order

ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_unique_order_code(db: Session, length: int = 6) -> str:
    for _ in range(10):
        suffix = "".join(secrets.choice(ALPHABET) for _ in range(length))
        code = f"MS-{suffix}"
        exists = db.scalar(select(Order.id).where(Order.order_code == code))
        if exists is None:
            return code
    raise RuntimeError("Failed to generate unique order code after 10 attempts.")


def mask_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    cleaned = phone.strip()
    if len(cleaned) <= 6:
        return "***"
    return f"{cleaned[:4]}***{cleaned[-4:]}"
