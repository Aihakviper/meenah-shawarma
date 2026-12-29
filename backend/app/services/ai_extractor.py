"""Decoupled AI menu extraction service (Gemini / OpenAI HTTP + deterministic dev fallback)."""

import json
import re
from typing import Any

import httpx

from app.core.config import settings
from app.schemas.whatsapp import (
    AIExtractedFulfillment,
    AIExtractedItem,
    AIExtractedModifier,
    AIExtractionResult,
)

WORD_NUMBERS = {
    "a": 1,
    "an": 1,
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


def _build_system_prompt(catalog: dict[str, Any]) -> str:
    return (
        "You are an order extraction engine for Meenah Shawarma in Nigeria.\n"
        "Given a customer's WhatsApp message and the active branch/menu/modifier catalog JSON below, "
        "return ONLY a valid JSON object matching this exact schema:\n"
        "{\n"
        '  "intent": "standard_order | bulk_catering | menu_inquiry | complaint | other",\n'
        '  "confidence_score": 0.0 to 1.0,\n'
        '  "needs_human_review": true or false,\n'
        '  "branch_guess": "branch slug or null",\n'
        '  "items": [{"menu_item_id": "uuid from catalog", "raw_name": "string", "quantity": 1, '
        '"modifiers": [{"modifier_id": "uuid", "name": "string"}], "special_instructions": "string or null"}],\n'
        '  "fulfillment": {"type": "delivery | pickup", "zone_guess": "zone name or null", "address": "string or null"},\n'
        '  "catering_details": {"event_date": null, "estimated_guests": null, "notes": null} or null,\n'
        '  "missing_fields": ["address", ...]\n'
        "}\n"
        "Never invent menu_item_id values outside the catalog. Never output prices.\n"
        f"CATALOG:\n{json.dumps(catalog)}"
    )


def _has_real_api_key() -> bool:
    key = (settings.AI_API_KEY or "").strip()
    return bool(key) and not key.startswith("your-") and key != "replace-me"


def _call_gemini(raw_message: str, catalog: dict[str, Any]) -> dict[str, Any]:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.AI_MODEL_NAME}:generateContent?key={settings.AI_API_KEY}"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": _build_system_prompt(catalog)}]},
        "contents": [{"role": "user", "parts": [{"text": raw_message}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(url, json=payload)
        resp.raise_for_status()
        data = resp.json()
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)


def _call_openai(raw_message: str, catalog: dict[str, Any]) -> dict[str, Any]:
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": settings.AI_MODEL_NAME,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _build_system_prompt(catalog)},
            {"role": "user", "content": raw_message},
        ],
    }
    headers = {"Authorization": f"Bearer {settings.AI_API_KEY}"}
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
        return json.loads(text)


def _deterministic_extract(raw_message: str, catalog: dict[str, Any]) -> AIExtractionResult:
    """Zero-cost deterministic fallback used in local dev/tests when AI_API_KEY is not configured."""
    lower = raw_message.lower()

    # Detect bulk catering inquiries
    if any(kw in lower for kw in ("catering", "wedding", "event", "birthday party", "corporate", "mini pack")) or re.search(
        r"\b([5-9]\d|\d{3,})\s*(shawarma|packs?|wraps?|pieces?|pcs)\b", lower
    ):
        return AIExtractionResult(
            intent="bulk_catering",
            confidence_score=0.91,
            needs_human_review=True,
            branch_guess=catalog["branches"][0]["slug"] if catalog.get("branches") else None,
            catering_details={"notes": raw_message},
        )

    # Branch detection
    branch_guess = catalog["branches"][0]["slug"] if catalog.get("branches") else None
    for br in catalog.get("branches", []):
        if br["state"].lower() in lower or br["slug"].lower() in lower:
            branch_guess = br["slug"]
            break

    # Fulfillment & zone detection
    fulfillment_type = "pickup" if "pickup" in lower or "pick up" in lower else "delivery"
    zone_guess = None
    for br in catalog.get("branches", []):
        if br["slug"] != branch_guess:
            continue
        for zone in br.get("delivery_zones", []):
            zone_tokens = [tok.strip().lower() for tok in re.split(r"[/,]", zone["name"]) if tok.strip()]
            if any(tok in lower for tok in zone_tokens):
                zone_guess = zone["name"]
                break

    address = None
    addr_match = re.search(r"\b(?:to|at|deliver to|address[:\s]+)\s+(.+)$", raw_message, re.IGNORECASE)
    if addr_match:
        address = addr_match.group(1).strip(" .")
    elif zone_guess:
        address = zone_guess

    # Menu item matching (prefer more specific names first)
    extracted_items: list[AIExtractedItem] = []
    menu_sorted = sorted(catalog.get("menu_items", []), key=lambda m: len(m["name"]), reverse=True)
    matched_ids: set[str] = set()

    for item in menu_sorted:
        item_lower = item["name"].lower()
        keywords = [w for w in re.findall(r"[a-z]+", item_lower) if w not in ("classic", "chilled", "grilled", "shawarma", "500ml", "75cl", "meenah", "signature")]
        matched = item_lower in lower
        if not matched and keywords:
            if item["category"].lower() == "shawarma":
                matched = "shawarma" in lower and any(k in lower for k in keywords)
            else:
                matched = any(k in lower for k in keywords if len(k) >= 4)

        if matched and item["id"] not in matched_ids:
            matched_ids.add(item["id"])
            # Look for quantity immediately before the item's key term
            qty = 1
            for token in [item_lower, *keywords]:
                m = re.search(
                    rf"\b(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s*(?:x\s*)?(?:\w+\s+){{0,2}}{re.escape(token)}\b",
                    lower,
                )
                if m:
                    raw_q = m.group(1)
                    qty = int(raw_q) if raw_q.isdigit() else WORD_NUMBERS.get(raw_q, 1)
                    break

            # Match applicable modifiers
            mods: list[AIExtractedModifier] = []
            seen_single_groups: set[str] = set()
            for mod in catalog.get("modifiers", []):
                if mod.get("applicable_category") and mod["applicable_category"] != item["category"]:
                    continue
                mod_lower = mod["name"].lower()
                mod_hit = mod_lower in lower or (
                    "cheese" in mod_lower and "cheese" in lower
                ) or (
                    "sausage" in mod_lower and "sausage" in lower
                ) or (
                    mod_lower == "extra spicy" and "extra spicy" in lower
                ) or (
                    mod_lower == "spicy" and "spicy" in lower and "extra spicy" not in lower
                ) or (
                    mod_lower == "mild" and ("mild" in lower or "no pepper" in lower)
                )
                if mod_hit:
                    if mod.get("selection_type") == "single":
                        if mod["group_name"] in seen_single_groups:
                            continue
                        seen_single_groups.add(mod["group_name"])
                    mods.append(AIExtractedModifier(modifier_id=mod["id"], name=mod["name"]))

            extracted_items.append(
                AIExtractedItem(
                    menu_item_id=item["id"],
                    raw_name=item["name"],
                    quantity=min(max(qty, 1), 200),
                    modifiers=mods,
                )
            )

    if not extracted_items:
        return AIExtractionResult(
            intent="other",
            confidence_score=0.35,
            needs_human_review=True,
            branch_guess=branch_guess,
            fulfillment=AIExtractedFulfillment(type=fulfillment_type, zone_guess=zone_guess, address=address),
            missing_fields=["items"],
        )

    missing_fields: list[str] = []
    if fulfillment_type == "delivery" and not address:
        missing_fields.append("address")
    if fulfillment_type == "delivery" and not zone_guess:
        missing_fields.append("delivery_zone")

    confidence = 0.92 if not missing_fields else 0.78
    return AIExtractionResult(
        intent="standard_order",
        confidence_score=confidence,
        needs_human_review=False,
        branch_guess=branch_guess,
        items=extracted_items,
        fulfillment=AIExtractedFulfillment(
            type=fulfillment_type,
            zone_guess=zone_guess,
            address=address,
        ),
        missing_fields=missing_fields,
    )


def extract_whatsapp_order(raw_message: str, catalog: dict[str, Any]) -> AIExtractionResult:
    """Call configured LLM provider if API key is present; otherwise run deterministic fallback."""
    if _has_real_api_key():
        try:
            provider = (settings.AI_PROVIDER or "gemini").lower()
            if provider == "openai":
                raw_json = _call_openai(raw_message, catalog)
            else:
                raw_json = _call_gemini(raw_message, catalog)
            return AIExtractionResult.model_validate(raw_json)
        except Exception:
            # Resilient fallback so an LLM outage flags human review cleanly instead of dropping the webhook
            return AIExtractionResult(
                intent="other",
                confidence_score=0.0,
                needs_human_review=True,
                missing_fields=["llm_unavailable"],
            )

    return _deterministic_extract(raw_message, catalog)
