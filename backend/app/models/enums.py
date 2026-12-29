from enum import Enum


class UserRole(str, Enum):
    SUPER_ADMIN = "super_admin"
    BRANCH_MANAGER = "branch_manager"
    CASHIER = "cashier"
    KITCHEN = "kitchen"


class OrderSource(str, Enum):
    WEB = "web"
    WHATSAPP_AI = "whatsapp_ai"


class FulfillmentType(str, Enum):
    DELIVERY = "delivery"
    PICKUP = "pickup"


class OrderStatus(str, Enum):
    DRAFT = "draft"
    AWAITING_TRANSFER = "awaiting_transfer"
    AWAITING_VERIFICATION = "awaiting_verification"
    PREPARING = "preparing"
    READY = "ready"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"
    EXPIRED = "expired"


class PaymentStatus(str, Enum):
    UNPAID = "unpaid"
    PENDING_VERIFICATION = "pending_verification"
    PAID = "paid"
    REJECTED = "rejected"


class ModifierSelectionType(str, Enum):
    SINGLE = "single"
    MULTIPLE = "multiple"


class CateringInvoiceStatus(str, Enum):
    DRAFT = "draft"
    SENT = "sent"
    DEPOSIT_PAID = "deposit_paid"
    FULLY_PAID = "fully_paid"
    CANCELLED = "cancelled"


class WhatsAppProcessingStatus(str, Enum):
    PENDING = "pending"
    PROCESSED = "processed"
    FAILED = "failed"


class InventoryMovementType(str, Enum):
    RESTOCK = "restock"
    ORDER_DEDUCTION = "order_deduction"
    USAGE = "usage"
    WASTAGE = "wastage"
    ADJUSTMENT = "adjustment"

