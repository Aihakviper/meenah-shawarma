from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.branch import utc_now
from app.models.enums import InventoryMovementType


class RawMaterial(Base):
    """Master catalog of raw ingredients/packaging shared across branches."""

    __tablename__ = "raw_materials"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, default="Ingredients")
    unit: Mapped[str] = mapped_column(String(30), nullable=False)  # e.g. kg, pcs, litres, packs
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    branch_stocks: Mapped[list["BranchRawMaterialStock"]] = relationship(
        back_populates="raw_material", cascade="all, delete-orphan"
    )
    recipes: Mapped[list["MenuItemRecipe"]] = relationship(
        back_populates="raw_material", cascade="all, delete-orphan"
    )


class BranchRawMaterialStock(Base):
    """Per-branch raw material stock level and reorder threshold."""

    __tablename__ = "branch_raw_material_stock"
    __table_args__ = (
        UniqueConstraint("branch_id", "raw_material_id", name="uq_branch_raw_material_pair"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    branch_id: Mapped[UUID] = mapped_column(
        ForeignKey("branches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_material_id: Mapped[UUID] = mapped_column(
        ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    current_qty: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), nullable=False, default=Decimal("0.000")
    )
    reorder_level: Mapped[Decimal] = mapped_column(
        Numeric(12, 3), nullable=False, default=Decimal("0.000")
    )
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    updated_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    raw_material: Mapped["RawMaterial"] = relationship(back_populates="branch_stocks")


class MenuItemRecipe(Base):
    """Optional recipe mapping: how much raw material 1 unit of a menu item consumes."""

    __tablename__ = "menu_item_recipes"
    __table_args__ = (
        UniqueConstraint("menu_item_id", "raw_material_id", name="uq_menu_item_recipe_pair"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    menu_item_id: Mapped[UUID] = mapped_column(
        ForeignKey("menu_items.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_material_id: Mapped[UUID] = mapped_column(
        ForeignKey("raw_materials.id", ondelete="CASCADE"), nullable=False, index=True
    )
    quantity_required: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)

    raw_material: Mapped["RawMaterial"] = relationship(back_populates="recipes")


class InventoryMovement(Base):
    """Immutable stock ledger recording restocks, order deductions, usage, wastage, and adjustments."""

    __tablename__ = "inventory_movements"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    branch_id: Mapped[UUID] = mapped_column(
        ForeignKey("branches.id", ondelete="CASCADE"), nullable=False, index=True
    )
    raw_material_id: Mapped[UUID] = mapped_column(
        ForeignKey("raw_materials.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    movement_type: Mapped[InventoryMovementType] = mapped_column(
        Enum(
            InventoryMovementType,
            name="inventory_movement_type_enum",
            values_callable=lambda e: [m.value for m in e],
        ),
        nullable=False,
        index=True,
    )
    quantity_delta: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    balance_after: Mapped[Decimal] = mapped_column(Numeric(12, 3), nullable=False)
    unit_cost: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    reference_order_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("orders.id", ondelete="SET NULL"), nullable=True, index=True
    )
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, nullable=False, index=True
    )
