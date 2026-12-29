from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import WhatsAppProcessingStatus


class AIExtractedModifier(BaseModel):
    modifier_id: str | None = None
    name: str


class AIExtractedItem(BaseModel):
    menu_item_id: str | None = None
    raw_name: str
    quantity: int = Field(default=1, ge=1, le=200)
    modifiers: list[AIExtractedModifier] = Field(default_factory=list)
    special_instructions: str | None = None


class AIExtractedFulfillment(BaseModel):
    type: str = "delivery"  # delivery | pickup
    zone_guess: str | None = None
    address: str | None = None


class AIExtractionResult(BaseModel):
    intent: str = "other"  # standard_order | bulk_catering | menu_inquiry | complaint | other
    confidence_score: float = Field(default=0.0, ge=0.0, le=1.0)
    needs_human_review: bool = False
    branch_guess: str | None = None
    items: list[AIExtractedItem] = Field(default_factory=list)
    fulfillment: AIExtractedFulfillment = Field(default_factory=AIExtractedFulfillment)
    catering_details: dict[str, Any] | None = None
    missing_fields: list[str] = Field(default_factory=list)


class WhatsAppLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    wamid: str
    sender_phone: str
    wa_user_id: str
    raw_message: str
    triage_result: str
    processing_status: WhatsAppProcessingStatus
    parsed_json: dict[str, Any] | None
    confidence_score: float | None
    linked_order_id: UUID | None
    linked_order_code: str | None = None
    needs_human_review: bool
    created_at: datetime


class WhatsAppSimulateRequest(BaseModel):
    sender_phone: str = Field(default="+2348093217741", min_length=7, max_length=30)
    message: str = Field(min_length=1, max_length=1500)
    message_type: str = Field(default="text")  # text | audio | sticker | image


class WhatsAppSimulateResponse(BaseModel):
    log: WhatsAppLogOut
    reply_text: str | None
    draft_order_code: str | None
    checkout_url: str | None
