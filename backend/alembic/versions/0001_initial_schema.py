"""Initial schema for Meenah Shawarma platform.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-29
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")

user_role_enum = sa.Enum(
    "super_admin", "branch_manager", "cashier", "kitchen", name="user_role_enum"
)
modifier_selection_type_enum = sa.Enum(
    "single", "multiple", name="modifier_selection_type_enum"
)
order_source_enum = sa.Enum("web", "whatsapp_ai", name="order_source_enum")
fulfillment_type_enum = sa.Enum("delivery", "pickup", name="fulfillment_type_enum")
order_status_enum = sa.Enum(
    "draft",
    "awaiting_transfer",
    "awaiting_verification",
    "preparing",
    "ready",
    "out_for_delivery",
    "delivered",
    "cancelled",
    "expired",
    name="order_status_enum",
)
payment_status_enum = sa.Enum(
    "unpaid",
    "pending_verification",
    "paid",
    "rejected",
    name="payment_status_enum",
)
catering_invoice_status_enum = sa.Enum(
    "draft",
    "sent",
    "deposit_paid",
    "fully_paid",
    "cancelled",
    name="catering_invoice_status_enum",
)
whatsapp_processing_status_enum = sa.Enum(
    "pending", "processed", "failed", name="whatsapp_processing_status_enum"
)


def upgrade() -> None:
    op.create_table(
        "branches",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("state", sa.String(length=100), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("address", sa.Text(), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("bank_name", sa.String(length=120), nullable=False),
        sa.Column("account_number", sa.String(length=30), nullable=False),
        sa.Column("account_name", sa.String(length=150), nullable=False),
        sa.Column("opening_hours_json", json_type, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_branches")),
        sa.UniqueConstraint("slug", name=op.f("uq_branches_slug")),
    )
    op.create_index(op.f("ix_branches_slug"), "branches", ["slug"], unique=True)
    op.create_index(op.f("ix_branches_state"), "branches", ["state"], unique=False)

    op.create_table(
        "delivery_zones",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("fee", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_delivery_zones_branch_id_branches"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_delivery_zones")),
        sa.UniqueConstraint("branch_id", "name", name="uq_delivery_zones_branch_name"),
    )
    op.create_index(op.f("ix_delivery_zones_branch_id"), "delivery_zones", ["branch_id"], unique=False)

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("phone", sa.String(length=30), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("role", user_role_enum, nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_users_branch_id_branches"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index(op.f("ix_users_branch_id"), "users", ["branch_id"], unique=False)
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "menu_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("category", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("base_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("image_url", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_menu_items")),
    )
    op.create_index(op.f("ix_menu_items_category"), "menu_items", ["category"], unique=False)

    op.create_table(
        "branch_menu_stock",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("menu_item_id", sa.Uuid(), nullable=False),
        sa.Column("is_available", sa.Boolean(), nullable=False),
        sa.Column("updated_by", sa.Uuid(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_branch_menu_stock_branch_id_branches"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["menu_item_id"],
            ["menu_items.id"],
            name=op.f("fk_branch_menu_stock_menu_item_id_menu_items"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["updated_by"],
            ["users.id"],
            name=op.f("fk_branch_menu_stock_updated_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_branch_menu_stock")),
        sa.UniqueConstraint("branch_id", "menu_item_id", name="uq_branch_menu_stock_pair"),
    )
    op.create_index(
        op.f("ix_branch_menu_stock_branch_id"), "branch_menu_stock", ["branch_id"], unique=False
    )
    op.create_index(
        op.f("ix_branch_menu_stock_menu_item_id"),
        "branch_menu_stock",
        ["menu_item_id"],
        unique=False,
    )

    op.create_table(
        "modifiers",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("group_name", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("applicable_category", sa.String(length=100), nullable=True),
        sa.Column("selection_type", modifier_selection_type_enum, nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_modifiers")),
    )
    op.create_index(
        op.f("ix_modifiers_applicable_category"), "modifiers", ["applicable_category"], unique=False
    )

    op.create_table(
        "orders",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_code", sa.String(length=20), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("delivery_zone_id", sa.Uuid(), nullable=True),
        sa.Column("delivery_zone_name", sa.String(length=150), nullable=True),
        sa.Column("source", order_source_enum, nullable=False),
        sa.Column("customer_name", sa.String(length=150), nullable=True),
        sa.Column("customer_phone", sa.String(length=30), nullable=True),
        sa.Column("wa_user_id", sa.String(length=64), nullable=True),
        sa.Column("fulfillment_type", fulfillment_type_enum, nullable=False),
        sa.Column("delivery_address", sa.Text(), nullable=True),
        sa.Column("subtotal", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("delivery_fee", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("status", order_status_enum, nullable=False),
        sa.Column("payment_status", payment_status_enum, nullable=False),
        sa.Column("receipt_url", sa.Text(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_orders_branch_id_branches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["delivery_zone_id"],
            ["delivery_zones.id"],
            name=op.f("fk_orders_delivery_zone_id_delivery_zones"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_orders")),
        sa.UniqueConstraint("order_code", name=op.f("uq_orders_order_code")),
    )
    op.create_index(op.f("ix_orders_branch_id"), "orders", ["branch_id"], unique=False)
    op.create_index(op.f("ix_orders_created_at"), "orders", ["created_at"], unique=False)
    op.create_index(op.f("ix_orders_order_code"), "orders", ["order_code"], unique=True)
    op.create_index(op.f("ix_orders_payment_status"), "orders", ["payment_status"], unique=False)
    op.create_index(op.f("ix_orders_status"), "orders", ["status"], unique=False)
    op.create_index(op.f("ix_orders_wa_user_id"), "orders", ["wa_user_id"], unique=False)

    op.create_table(
        "order_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("order_id", sa.Uuid(), nullable=False),
        sa.Column("menu_item_id", sa.Uuid(), nullable=False),
        sa.Column("item_name_snapshot", sa.String(length=150), nullable=False),
        sa.Column("quantity", sa.Integer(), nullable=False),
        sa.Column("unit_price", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.Column("modifiers_json", json_type, nullable=False),
        sa.Column("special_instructions", sa.Text(), nullable=True),
        sa.Column("line_total", sa.Numeric(precision=10, scale=2), nullable=False),
        sa.ForeignKeyConstraint(
            ["menu_item_id"],
            ["menu_items.id"],
            name=op.f("fk_order_items_menu_item_id_menu_items"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["order_id"],
            ["orders.id"],
            name=op.f("fk_order_items_order_id_orders"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_order_items")),
    )
    op.create_index(op.f("ix_order_items_order_id"), "order_items", ["order_id"], unique=False)

    op.create_table(
        "catering_invoices",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("invoice_number", sa.String(length=30), nullable=False),
        sa.Column("branch_id", sa.Uuid(), nullable=False),
        sa.Column("client_name", sa.String(length=150), nullable=False),
        sa.Column("client_phone", sa.String(length=30), nullable=False),
        sa.Column("event_date", sa.Date(), nullable=False),
        sa.Column("event_location", sa.Text(), nullable=False),
        sa.Column("line_items_json", json_type, nullable=False),
        sa.Column("subtotal", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("discount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("deposit_required", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("amount_paid", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("status", catering_invoice_status_enum, nullable=False),
        sa.Column("receipt_url", sa.Text(), nullable=True),
        sa.Column("pdf_url", sa.Text(), nullable=True),
        sa.Column("created_by", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_catering_invoices_branch_id_branches"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_catering_invoices_created_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_catering_invoices")),
        sa.UniqueConstraint("invoice_number", name=op.f("uq_catering_invoices_invoice_number")),
    )
    op.create_index(
        op.f("ix_catering_invoices_branch_id"), "catering_invoices", ["branch_id"], unique=False
    )
    op.create_index(
        op.f("ix_catering_invoices_invoice_number"),
        "catering_invoices",
        ["invoice_number"],
        unique=True,
    )
    op.create_index(
        op.f("ix_catering_invoices_status"), "catering_invoices", ["status"], unique=False
    )

    op.create_table(
        "whatsapp_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("wamid", sa.String(length=128), nullable=False),
        sa.Column("sender_phone", sa.String(length=30), nullable=False),
        sa.Column("wa_user_id", sa.String(length=64), nullable=False),
        sa.Column("raw_message", sa.Text(), nullable=False),
        sa.Column("triage_result", sa.String(length=50), nullable=False),
        sa.Column("processing_status", whatsapp_processing_status_enum, nullable=False),
        sa.Column("parsed_json", json_type, nullable=True),
        sa.Column("confidence_score", sa.Float(), nullable=True),
        sa.Column("linked_order_id", sa.Uuid(), nullable=True),
        sa.Column("needs_human_review", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["linked_order_id"],
            ["orders.id"],
            name=op.f("fk_whatsapp_logs_linked_order_id_orders"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_whatsapp_logs")),
        sa.UniqueConstraint("wamid", name=op.f("uq_whatsapp_logs_wamid")),
    )
    op.create_index(
        op.f("ix_whatsapp_logs_created_at"), "whatsapp_logs", ["created_at"], unique=False
    )
    op.create_index(
        op.f("ix_whatsapp_logs_needs_human_review"),
        "whatsapp_logs",
        ["needs_human_review"],
        unique=False,
    )
    op.create_index(
        op.f("ix_whatsapp_logs_processing_status"),
        "whatsapp_logs",
        ["processing_status"],
        unique=False,
    )
    op.create_index(op.f("ix_whatsapp_logs_wa_user_id"), "whatsapp_logs", ["wa_user_id"], unique=False)
    op.create_index(op.f("ix_whatsapp_logs_wamid"), "whatsapp_logs", ["wamid"], unique=True)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("branch_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("entity_type", sa.String(length=100), nullable=False),
        sa.Column("entity_id", sa.String(length=64), nullable=False),
        sa.Column("metadata_json", json_type, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
            name=op.f("fk_audit_logs_actor_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["branch_id"],
            ["branches.id"],
            name=op.f("fk_audit_logs_branch_id_branches"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(op.f("ix_audit_logs_action"), "audit_logs", ["action"], unique=False)
    op.create_index(op.f("ix_audit_logs_actor_id"), "audit_logs", ["actor_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_branch_id"), "audit_logs", ["branch_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_created_at"), "audit_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_table("audit_logs")
    op.drop_table("whatsapp_logs")
    op.drop_table("catering_invoices")
    op.drop_table("order_items")
    op.drop_table("orders")
    op.drop_table("modifiers")
    op.drop_table("branch_menu_stock")
    op.drop_table("menu_items")
    op.drop_table("users")
    op.drop_table("delivery_zones")
    op.drop_table("branches")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        for enum_type in (
            whatsapp_processing_status_enum,
            catering_invoice_status_enum,
            payment_status_enum,
            order_status_enum,
            fulfillment_type_enum,
            order_source_enum,
            modifier_selection_type_enum,
            user_role_enum,
        ):
            enum_type.drop(bind, checkfirst=True)
