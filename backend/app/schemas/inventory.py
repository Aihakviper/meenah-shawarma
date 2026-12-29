from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import InventoryMovementType


class RawMaterialCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    category: str = Field(default="Ingredients", min_length=2, max_length=80)
    unit: str = Field(min_length=1, max_length=30)
    initial_qty: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0"))
    reorder_level: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0"))
    unit_cost: Decimal | None = Field(default=None, ge=Decimal("0"))


class BranchInventoryUpdateRequest(BaseModel):
    reorder_level: Decimal | None = Field(default=None, ge=Decimal("0"))
    unit_cost: Decimal | None = Field(default=None, ge=Decimal("0"))


class InventoryMovementCreateRequest(BaseModel):
    movement_type: InventoryMovementType
    quantity: Decimal = Field(description="Positive quantity for restock/usage/wastage; signed delta for adjustment.")
    unit_cost: Decimal | None = Field(default=None, ge=Decimal("0"))
    note: str | None = Field(default=None, max_length=500)


class BranchRawMaterialOut(BaseModel):
    raw_material_id: UUID
    branch_id: UUID
    name: str
    category: str
    unit: str
    current_qty: Decimal
    reorder_level: Decimal
    unit_cost: Decimal | None
    is_low_stock: bool
    updated_at: datetime


class InventoryMovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    branch_id: UUID
    raw_material_id: UUID
    raw_material_name: str
    unit: str
    movement_type: InventoryMovementType
    quantity_delta: Decimal
    balance_after: Decimal
    unit_cost: Decimal | None
    reference_order_id: UUID | None
    note: str | None
    actor_id: UUID | None
    created_at: datetime


class RecipeIngredientInput(BaseModel):
    raw_material_id: UUID
    quantity_required: Decimal = Field(gt=Decimal("0"))


class MenuItemRecipeUpdateRequest(BaseModel):
    ingredients: list[RecipeIngredientInput]


class MenuItemRecipeOut(BaseModel):
    menu_item_id: UUID
    raw_material_id: UUID
    raw_material_name: str
    unit: str
    quantity_required: Decimal
