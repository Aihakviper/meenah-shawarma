from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.enums import ModifierSelectionType, UserRole


# --- Branches & Delivery Zones ---
class DeliveryZoneCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    fee: Decimal = Field(ge=Decimal("0"))
    is_active: bool = True


class DeliveryZoneUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    fee: Decimal | None = Field(default=None, ge=Decimal("0"))
    is_active: bool | None = None


class DeliveryZoneAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    branch_id: UUID
    name: str
    fee: Decimal
    is_active: bool


class BranchCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    state: str = Field(min_length=2, max_length=100)
    slug: str = Field(min_length=2, max_length=100, pattern=r"^[a-z0-9-]+$")
    address: str = Field(min_length=3, max_length=500)
    phone: str = Field(min_length=7, max_length=30)
    bank_name: str = Field(min_length=2, max_length=120)
    account_number: str = Field(min_length=6, max_length=30)
    account_name: str = Field(min_length=2, max_length=150)
    opening_hours_json: dict[str, Any] = Field(default_factory=lambda: {"daily": "10:00-22:00"})


class BranchUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    address: str | None = Field(default=None, min_length=3, max_length=500)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    bank_name: str | None = Field(default=None, min_length=2, max_length=120)
    account_number: str | None = Field(default=None, min_length=6, max_length=30)
    account_name: str | None = Field(default=None, min_length=2, max_length=150)
    opening_hours_json: dict[str, Any] | None = None
    is_active: bool | None = None


class BranchAdminOut(BaseModel):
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
    is_active: bool
    delivery_zones: list[DeliveryZoneAdminOut] = Field(default_factory=list)


# --- Menu Items & Modifiers ---
class MenuItemCreate(BaseModel):
    category: str = Field(min_length=2, max_length=100)
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    base_price: Decimal = Field(ge=Decimal("0"))
    image_url: str | None = Field(default=None, max_length=500)


class MenuItemUpdate(BaseModel):
    category: str | None = Field(default=None, min_length=2, max_length=100)
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=500)
    base_price: Decimal | None = Field(default=None, ge=Decimal("0"))
    image_url: str | None = Field(default=None, max_length=500)
    is_active: bool | None = None


class MenuItemAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category: str
    name: str
    description: str | None
    base_price: Decimal
    image_url: str | None
    is_active: bool
    recipe_count: int = 0


class ModifierCreate(BaseModel):
    group_name: str = Field(min_length=2, max_length=100)
    name: str = Field(min_length=2, max_length=120)
    price: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    applicable_category: str | None = Field(default=None, max_length=100)
    selection_type: ModifierSelectionType = ModifierSelectionType.MULTIPLE


class ModifierAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    group_name: str
    name: str
    price: Decimal
    applicable_category: str | None
    selection_type: ModifierSelectionType
    is_active: bool


# --- Staff Accounts ---
class StaffUserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    phone: str = Field(min_length=7, max_length=30)
    password: str = Field(min_length=8, max_length=128)
    role: UserRole
    branch_id: UUID | None = None


class StaffUserUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    phone: str | None = Field(default=None, min_length=7, max_length=30)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    is_active: bool | None = None


class StaffUserAdminOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: EmailStr
    phone: str
    role: UserRole
    branch_id: UUID | None
    is_active: bool
    created_at: datetime
