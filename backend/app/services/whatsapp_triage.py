"""Rule-based WhatsApp triage gatekeeper to protect Meta reply quotas and LLM spend."""

import re
from dataclasses import dataclass

GREETING_PATTERNS = re.compile(
    r"^(hi|hello|hey|salam|assalamu\s*alaikum|aslm|good\s*(morning|afternoon|evening)|how\s*far|yo|ok|okay|thanks|thank\s*you|alhamdulillah|noted|sure|yes|no|nagode|👍|🙏|🔥|❤️)[!.?\s]*$",
    re.IGNORECASE,
)

COMPLAINT_KEYWORDS = (
    "late",
    "cold",
    "missing",
    "refund",
    "wrong order",
    "wrong item",
    "spoilt",
    "spoiled",
    "burnt",
    "complain",
    "complaint",
    "scam",
    "rude",
    "where is my order",
    "not delivered",
)

MENU_INQUIRY_KEYWORDS = (
    "menu",
    "price",
    "prices",
    "price list",
    "how much",
    "what do you sell",
    "location",
    "address",
    "opening hours",
    "are you open",
)

ORDER_HINT_PATTERN = re.compile(
    r"\b(\d+|one|two|three|four|five|six|ten|send|order|want|need|give me|abeg|dan\s*allah|ina\s*son|kawo|zuwa|deliver|pickup|pick\s*up|shawarma|zobo|fries|platter|catering|event|wedding|mini\s*pack|kano|zaria|samaru|tarauni|kongo|hanwa|hotoro|buk|abu)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class TriageDecision:
    code: str  # IGNORE_GREETING | HUMAN_HANDOFF | RULE_MENU_LINK | FORWARD_TO_AI
    reason: str
    needs_human_review: bool = False


def triage_incoming_message(
    raw_message: str,
    message_type: str = "text",
    *,
    has_recent_context: bool = False,
) -> TriageDecision:
    msg_type = (message_type or "text").lower()
    text = (raw_message or "").strip()

    # 1. Stickers & reactions: never waste LLM or paid reply quota
    if msg_type in ("sticker", "reaction"):
        return TriageDecision(code="IGNORE_GREETING", reason=f"Ignored non-actionable {msg_type}")

    # 2. Voice notes / video / non-receipt media -> direct human handoff
    if msg_type in ("audio", "voice", "video", "document", "image"):
        return TriageDecision(
            code="HUMAN_HANDOFF",
            reason=f"Media message ({msg_type}) routed directly to staff",
            needs_human_review=True,
        )

    if not text:
        return TriageDecision(code="IGNORE_GREETING", reason="Empty message body")

    lower = text.lower()

    # 3. Complaints always escalate straight to a human before any AI attempt
    if any(keyword in lower for keyword in COMPLAINT_KEYWORDS):
        return TriageDecision(
            code="HUMAN_HANDOFF",
            reason="Complaint keyword detected",
            needs_human_review=True,
        )

    # 4. Short greetings / acknowledgements
    if GREETING_PATTERNS.match(text):
        return TriageDecision(code="IGNORE_GREETING", reason="Short greeting or acknowledgement")

    # 5. Simple menu / price link requests (no explicit order quantities/items)
    has_menu_kw = any(kw in lower for kw in MENU_INQUIRY_KEYWORDS)
    has_qty_or_catering = bool(re.search(r"\b(\d+|catering|wedding|event|deliver|send|kawo)\b", lower))
    if has_menu_kw and not has_qty_or_catering and not has_recent_context:
        return TriageDecision(code="RULE_MENU_LINK", reason="Simple menu/price/location inquiry")

    # 6. Order, catering, or active multi-message follow-up (e.g. customer sending address separately)
    if has_recent_context or ORDER_HINT_PATTERN.search(text) or len(text.split()) >= 4:
        reason = (
            "Follow-up message within active conversation window"
            if has_recent_context
            else "Potential order or catering request"
        )
        return TriageDecision(code="FORWARD_TO_AI", reason=reason)

    return TriageDecision(code="IGNORE_GREETING", reason="Unstructured short chatter")
