from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import (
    FulfillmentType,
    ModifierSelectionType,
    OrderSource,
    OrderStatus,
    PaymentStatus,
)


class DeliveryZonePublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    fee: Decimal


class BranchPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    state: str
    slug: str
    address: str
    phone: str
    bank_name: str
    account_number: str
    account_name: str
    opening_hours_json: dict[str, Any]
    delivery_zones: list[DeliveryZonePublic] = Field(default_factory=list)


class ModifierPublic(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    group_name: str
    name: str
    price: Decimal
    applicable_category: str | None
    selection_type: ModifierSelectionType


class MenuItemWithStock(BaseModel):
    id: UUID
    category: str
    name: str
    description: str | None
    base_price: Decimal
    image_url: str | None
    is_available: bool


class BranchMenuResponse(BaseModel):
    branch: BranchPublic
    categories: list[str]
    items: list[MenuItemWithStock]
    modifiers: list[ModifierPublic]


class OrderItemCreate(BaseModel):
    menu_item_id: UUID
    quantity: int = Field(ge=1, le=200)
    modifier_ids: list[UUID] = Field(default_factory=list)
    special_instructions: str | None = Field(default=None, max_length=300)


class PublicOrderCreate(BaseModel):
    branch_id: UUID
    customer_name: str = Field(min_length=2, max_length=150)
    customer_phone: str = Field(min_length=7, max_length=30)
    fulfillment_type: FulfillmentType = FulfillmentType.DELIVERY
    delivery_zone_id: UUID | None = None
    delivery_address: str | None = Field(default=None, max_length=500)
    items: list[OrderItemCreate] = Field(min_length=1)


class DraftOrderConfirm(BaseModel):
    customer_name: str = Field(min_length=2, max_length=150)
    customer_phone: str = Field(min_length=7, max_length=30)
    fulfillment_type: FulfillmentType = FulfillmentType.DELIVERY
    delivery_zone_id: UUID | None = None
    delivery_address: str | None = Field(default=None, max_length=500)
    items: list[OrderItemCreate] | None = None


class OrderItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    menu_item_id: UUID
    item_name_snapshot: str
    quantity: int
    unit_price: Decimal
    modifiers_json: list[dict[str, Any]]
    special_instructions: str | None
    line_total: Decimal


class OrderPublicOut(BaseModel):
    id: UUID
    order_code: str
    branch_id: UUID
    source: OrderSource
    customer_name: str | None
    customer_phone_masked: str | None
    fulfillment_type: FulfillmentType
    delivery_zone_name: str | None
    delivery_address: str | None
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    status: OrderStatus
    payment_status: PaymentStatus
    receipt_url: str | None
    rejection_reason: str | None
    expires_at: datetime | None
    created_at: datetime
    bank_name: str
    account_number: str
    account_name: str
    items: list[OrderItemOut]


class OrderAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    order_code: str
    branch_id: UUID
    source: OrderSource
    customer_name: str | None
    customer_phone: str | None
    fulfillment_type: FulfillmentType
    delivery_zone_name: str | None
    delivery_address: str | None
    subtotal: Decimal
    delivery_fee: Decimal
    total_amount: Decimal
    status: OrderStatus
    payment_status: PaymentStatus
    receipt_url: str | None
    rejection_reason: str | None
    created_at: datetime
    items: list[OrderItemOut]


class OrderVerifyRequest(BaseModel):
    approved: bool
    rejection_reason: str | None = Field(default=None, max_length=300)


class OrderStatusUpdateRequest(BaseModel):
    status: OrderStatus


class StockToggleRequest(BaseModel):
    is_available: bool
