"""Add raw material inventory, recipe mapping, and movement ledger tables.

Revision ID: 0002_raw_material_inventory
Revises: 0001_initial_schema
Create Date: 2026-12-30
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_raw_material_inventory"
down_revision: Union[str, Sequence[str], None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

inventory_movement_type_enum = sa.Enum(
    "restock",
    "order_deduction",
    "usage",
    "wastage",
    "adjustment",
    name="inventory_movement_type_enum",
)


def upgrade() -> None:
    op.create_table(
        "raw_materials",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("unit", sa.String(length=30), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_raw_materials")),
        sa.UniqueConstraint("name", name=op.f("uq_raw_materials_name")),
    )
    op.create_index(op.f("ix_raw_materials_name"), "raw_materials", ["name"], unique=True)

    op.create_table(
        "branch_raw_material_stock",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("raw_material_id", sa.Uuid(), nullable=False),
        sa.Column("current_qty", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("reorder_level", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_branch_raw_material_stock_branch_id_branches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["raw_material_id"],
            ["raw_materials.id"],
            name=op.f("fk_branch_raw_material_stock_raw_material_id_raw_materials"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name=op.f("fk_branch_raw_material_stock_updated_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_branch_raw_material_stock")),
        sa.UniqueConstraint("branch_id", "raw_material_id", name="uq_branch_raw_material_pair"),
    )
    op.create_index(
        op.f("ix_branch_raw_material_stock_branch_id"),
        "branch_raw_material_stock",
        ["branch_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_branch_raw_material_stock_raw_material_id"),
        "branch_raw_material_stock",
        ["raw_material_id"],
        unique=False,
    )

    op.create_table(
        "menu_item_recipes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("menu_item_id", sa.Uuid(), nullable=False),
        sa.Column("raw_material_id", sa.Uuid(), nullable=False),
        sa.Column("quantity_required", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.ForeignKeyConstraint(
            ["menu_item_id"],
            ["menu_items.id"],
            name=op.f("fk_menu_item_recipes_menu_item_id_menu_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["raw_material_id"],
            ["raw_materials.id"],
            name=op.f("fk_menu_item_recipes_raw_material_id_raw_materials"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_menu_item_recipes")),
        sa.UniqueConstraint("menu_item_id", "raw_material_id", name="uq_menu_item_recipe_pair"),
    )
    op.create_index(
        op.f("ix_menu_item_recipes_menu_item_id"),
        "menu_item_recipes",
        ["menu_item_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_menu_item_recipes_raw_material_id"),
        "menu_item_recipes",
        ["raw_material_id"],
        unique=False,
    )

    op.create_table(
        "inventory_movements",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("raw_material_id", sa.Uuid(), nullable=False),
        sa.Column("movement_type", inventory_movement_type_enum, nullable=False),
        sa.Column("quantity_delta", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("balance_after", sa.Numeric(precision=12, scale=3), nullable=False),
        sa.Column("unit_cost", sa.Numeric(precision=10, scale=2), nullable=True),
        sa.Column("reference_order_id", sa.Uuid(), nullable=True),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_inventory_movements_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_inventory_movements_branch_id_branches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["raw_material_id"],
            ["raw_materials.id"],
            name=op.f("fk_inventory_movements_raw_material_id_raw_materials"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reference_order_id"],
            ["orders.id"],
            name=op.f("fk_inventory_movements_reference_order_id_orders"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inventory_movements")),
    )
    op.create_index(
        op.f("ix_inventory_movements_actor_id"), "inventory_movements", ["actor_id"], unique=False
    )
    op.create_index(
        op.f("ix_inventory_movements_branch_id"), "inventory_movements", ["branch_id"], unique=False
    )
    op.create_index(
        op.f("ix_inventory_movements_created_at"),
        "inventory_movements",
        ["created_at"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_movements_movement_type"),
        "inventory_movements",
        ["movement_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_movements_raw_material_id"),
        "inventory_movements",
        ["raw_material_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_inventory_movements_reference_order_id"),
        "inventory_movements",
        ["reference_order_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("inventory_movements")
    op.drop_table("menu_item_recipes")
    op.drop_table("branch_raw_material_stock")
    op.drop_table("raw_materials")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        inventory_movement_type_enum.drop(bind, checkfirst=True)
