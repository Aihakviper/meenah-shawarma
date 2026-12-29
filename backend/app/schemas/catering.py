from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CateringInvoiceStatus


class CateringLineItemIn(BaseModel):
    description: str = Field(min_length=2, max_length=200)
    quantity: int = Field(ge=1, le=50000)
    unit_price: Decimal = Field(ge=Decimal("0"))


class CateringInvoiceCreate(BaseModel):
    branch_id: UUID | None = None
    client_name: str = Field(min_length=2, max_length=150)
    client_phone: str = Field(min_length=7, max_length=30)
    event_date: date
    event_location: str = Field(min_length=3, max_length=500)
    line_items: list[CateringLineItemIn] = Field(min_length=1)
    discount: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    deposit_percent: int = Field(default=50, ge=10, le=100)
    amount_paid: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    mark_as_sent: bool = False


class CateringPaymentRecordRequest(BaseModel):
    payment_amount: Decimal = Field(gt=Decimal("0"))
    receipt_url: str | None = Field(default=None, max_length=500)


class CateringInvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    invoice_number: str
    branch_id: UUID
    branch_name: str
    branch_state: str
    branch_address: str
    branch_phone: str
    bank_name: str
    account_number: str
    account_name: str
    client_name: str
    client_phone: str
    event_date: date
    event_location: str
    line_items_json: list[dict[str, Any]]
    subtotal: Decimal
    discount: Decimal
    total_amount: Decimal
    deposit_required: Decimal
    amount_paid: Decimal
    balance_due: Decimal
    status: CateringInvoiceStatus
    receipt_url: str | None
    pdf_url: str | None
    created_at: datetime
