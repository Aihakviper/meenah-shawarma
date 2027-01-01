"""Decoupled AI menu extraction service (Gemini / OpenAI HTTP + Kano/Zaria few-shot prompting + telemetry)."""

import json
import logging
import re
import time
from dataclasses import dataclass
from typing import Any

import httpx

from app.core.config import settings
from app.schemas.whatsapp import (
    AIExtractedFulfillment,
    AIExtractedItem,
    AIExtractedModifier,
    AIExtractionResult,
)

logger = logging.getLogger(__name__)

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
    "daya": 1,
    "biyu": 2,
    "uku": 3,
    "hudu": 4,
    "biyar": 5,
}

SPECIAL_INSTRUCTION_PATTERNS = (
    (re.compile(r"\bno\s+cabbage\b", re.IGNORECASE), "No cabbage"),
    (re.compile(r"\bno\s+onions?\b", re.IGNORECASE), "No onions"),
    (re.compile(r"\bno\s+pepper\b", re.IGNORECASE), "No pepper"),
    (re.compile(r"\bcut\s+(?:in|into)\s+(?:2|two|half|halves)\b", re.IGNORECASE), "Cut into 2 halves"),
    (re.compile(r"\bextra\s+toasted\b", re.IGNORECASE), "Extra toasted"),
    (re.compile(r"\bless\s+sauce\b", re.IGNORECASE), "Less sauce"),
    (re.compile(r"\bextra\s+sauce\b", re.IGNORECASE), "Extra sauce"),
)


@dataclass
class AIExtractionOutcome:
    result: AIExtractionResult
    meta: dict[str, Any]


def _build_system_prompt(catalog: dict[str, Any]) -> str:
    return (
        "You are an order extraction engine for Meenah Shawarma operating in Kano and Zaria (Kaduna State), Nigeria.\n"
        "Customers frequently write in Nigerian English, Pidgin, or Hausa-mixed English (e.g. 'abeg', 'dan Allah', 'ina son', 'zuwa', 'biyu'=2, 'uku'=3) "
        "and may split one order across multiple rapid WhatsApp messages.\n\n"
        "Given the conversation transcript (ordered oldest to newest) and the active catalog JSON below, "
        "return ONLY a valid JSON object matching this exact schema:\n"
        "{\n"
        '  "intent": "standard_order | bulk_catering | menu_inquiry | complaint | other",\n'
        '  "confidence_score": 0.0 to 1.0,\n'
        '  "needs_human_review": true or false,\n'
        '  "branch_guess": "kano-main or zaria-main (exact slug from catalog) or null",\n'
        '  "items": [{"menu_item_id": "uuid from catalog", "raw_name": "string", "quantity": 1, '
        '"modifiers": [{"modifier_id": "uuid", "name": "string"}], "special_instructions": "string or null"}],\n'
        '  "fulfillment": {"type": "delivery | pickup", "zone_guess": "exact zone name from catalog or null", "address": "string or null"},\n'
        '  "catering_details": {"event_date": null, "estimated_guests": null, "notes": null} or null,\n'
        '  "missing_fields": ["address", "delivery_zone"]\n'
        "}\n\n"
        "STRICT RULES:\n"
        "1. Never invent menu_item_id or modifier_id values outside CATALOG. Never output prices.\n"
        "2. Route Kano zones (Tarauni, Nasarawa GRA, Zoo Road, Hotoro, Sabon Gari Kano, BUK) -> branch_guess 'kano-main'.\n"
        "3. Route Zaria zones (Samaru, ABU, GRA Zaria, PZ, Kwangila, Hanwa, Tudun Wada, Kongo) -> branch_guess 'zaria-main'.\n"
        "4. Merge details across all messages in the conversation window (e.g. message 1 has items, message 2 has location).\n"
        "5. Large event/wedding/corporate requests (>= 30 packs or mentioning catering/wedding/event) -> intent='bulk_catering', needs_human_review=true.\n\n"
        "FEW-SHOT EXAMPLES:\n"
        "- User: 'Salam abeg send 2 beef shawarma extra cheese no cabbage and 1 zobo to Tarauni near NNPC'\n"
        "  -> intent='standard_order', confidence_score=0.95, branch_guess='kano-main', items=[2x Classic Beef Shawarma (Extra Cheese, special_instructions='No cabbage'), 1x Chilled Zobo], zone_guess='Tarauni', address='Tarauni near NNPC'.\n"
        "- User msg 1: 'Dan Allah ina son 2 chicken shawarma' | msg 2: 'zuwa Samaru Zaria kusa da ABU main gate'\n"
        "  -> intent='standard_order', confidence_score=0.93, branch_guess='zaria-main', items=[2x Classic Chicken Shawarma], zone_guess='Samaru / ABU Main Campus', address='Samaru Zaria kusa da ABU main gate'.\n"
        "- User: 'We need 150 mini shawarma packs for wedding in GRA Zaria'\n"
        "  -> intent='bulk_catering', confidence_score=0.92, needs_human_review=true, branch_guess='zaria-main'.\n\n"
        f"CATALOG:\n{json.dumps(catalog)}"
    )


def _format_conversation_input(
    raw_message: str, conversation_history: list[str] | None = None
) -> str:
    history = [m.strip() for m in (conversation_history or []) if m and m.strip()]
    if not history:
        return raw_message.strip()
    lines = [f"[Earlier message {idx + 1}]: {msg}" for idx, msg in enumerate(history)]
    lines.append(f"[Latest message]: {raw_message.strip()}")
    return "\n".join(lines)


def _parse_json_safely(raw_text: str) -> dict[str, Any]:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return json.loads(cleaned)


def _has_real_api_key() -> bool:
    key = (settings.AI_API_KEY or "").strip()
    return bool(key) and not key.startswith("your-") and key != "replace-me"


def _call_gemini(user_prompt: str, catalog: dict[str, Any]) -> dict[str, Any]:
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.AI_MODEL_NAME}:generateContent?key={settings.AI_API_KEY}"
    )
    payload = {
        "systemInstruction": {"parts": [{"text": _build_system_prompt(catalog)}]},
        "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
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
        return _parse_json_safely(text)


def _call_openai(user_prompt: str, catalog: dict[str, Any]) -> dict[str, Any]:
    url = "https://api.openai.com/v1/chat/completions"
    payload = {
        "model": settings.AI_MODEL_NAME,
        "temperature": 0.1,
        "response_format": {"type": "json_object"},
        "messages": [
            {"role": "system", "content": _build_system_prompt(catalog)},
            {"role": "user", "content": user_prompt},
        ],
    }
    headers = {"Authorization": f"Bearer {settings.AI_API_KEY}"}
    with httpx.Client(timeout=15.0) as client:
        resp = client.post(url, json=payload, headers=headers)
        resp.raise_for_status()
        text = resp.json()["choices"][0]["message"]["content"]
        return _parse_json_safely(text)


def _detect_branch_and_zone(combined_lower: str, catalog: dict[str, Any]) -> tuple[str | None, str | None]:
    branches = catalog.get("branches", [])
    if not branches:
        return None, None

    # 1. Prefer explicit region/city match first (Kano vs Zaria/Kaduna)
    explicit_branch_slug: str | None = None
    for br in branches:
        tokens = [
            br["slug"].lower(),
            br["state"].lower(),
            *[t.strip().lower() for t in re.split(r"[\s()/-]+", br["state"]) if len(t.strip()) >= 4],
            *[t.strip().lower() for t in re.split(r"[\s()/-]+", br["name"]) if len(t.strip()) >= 4],
        ]
        if any(tok in combined_lower for tok in set(tokens) - {"meenah", "shawarma", "main"}):
            explicit_branch_slug = br["slug"]
            break

    # 2. Match delivery zones (searching explicit branch first, then all branches so 'Samaru' auto-routes to Zaria!)
    ordered_branches = (
        sorted(branches, key=lambda b: 0 if b["slug"] == explicit_branch_slug else 1)
        if explicit_branch_slug
        else branches
    )
    for br in ordered_branches:
        for zone in br.get("delivery_zones", []):
            zone_tokens = [
                tok.strip().lower()
                for tok in re.split(r"[/,]", zone["name"])
                if len(tok.strip()) >= 2
            ]
            # Also match distinct landmarks like ABU, BUK, Samaru, Tarauni, Kongo, Hanwa, PZ
            expanded = set(zone_tokens)
            for tok in zone_tokens:
                for word in re.findall(r"[a-z]+", tok):
                    if len(word) >= 4 or word in ("abu", "buk", "gra", "pz"):
                        expanded.add(word)
            for candidate in expanded:
                if candidate in ("main", "site", "road", "campus", "old", "new", "zaria", "kano"):
                    continue
                if re.search(rf"\b{re.escape(candidate)}\b", combined_lower):
                    return br["slug"], zone["name"]

    return explicit_branch_slug or branches[0]["slug"], None


def _extract_special_instructions(combined_text: str) -> str | None:
    notes = [label for pattern, label in SPECIAL_INSTRUCTION_PATTERNS if pattern.search(combined_text)]
    return ", ".join(notes) if notes else None


def _deterministic_extract(
    raw_message: str,
    catalog: dict[str, Any],
    conversation_history: list[str] | None = None,
) -> AIExtractionResult:
    """Zero-cost deterministic fallback supporting Kano/Zaria zones, Pidgin/Hausa hints, and split messages."""
    combined = " ".join([*(conversation_history or []), raw_message]).strip()
    lower = combined.lower()

    branch_guess, zone_guess = _detect_branch_and_zone(lower, catalog)

    # Detect bulk catering inquiries
    if any(
        kw in lower for kw in ("catering", "wedding", "event", "birthday party", "corporate", "mini pack")
    ) or re.search(r"\b([3-9]\d|\d{3,})\s*(shawarma|packs?|wraps?|pieces?|pcs)\b", lower):
        return AIExtractionResult(
            intent="bulk_catering",
            confidence_score=0.91,
            needs_human_review=True,
            branch_guess=branch_guess,
            catering_details={"notes": combined},
        )

    fulfillment_type = "pickup" if ("pickup" in lower or "pick up" in lower) else "delivery"

    address = None
    addr_match = re.search(
        r"\b(?:to|zuwa|at|deliver to|address[:\s]+)\s+([^\n]+)$", combined, re.IGNORECASE
    )
    if addr_match:
        address = addr_match.group(1).strip(" .")
    elif zone_guess:
        # If the latest follow-up message itself contains the location/landmark, keep the full latest line as address
        if conversation_history and any(
            w in raw_message.lower() for w in re.findall(r"[a-z]{3,}", zone_guess.lower())
        ):
            address = raw_message.strip(" .")
        else:
            address = zone_guess

    special_instructions = _extract_special_instructions(combined)

    # Menu item matching (prefer more specific names first)
    extracted_items: list[AIExtractedItem] = []
    menu_sorted = sorted(catalog.get("menu_items", []), key=lambda m: len(m["name"]), reverse=True)
    matched_ids: set[str] = set()

    for item in menu_sorted:
        item_lower = item["name"].lower()
        keywords = [
            w
            for w in re.findall(r"[a-z]+", item_lower)
            if w
            not in (
                "classic",
                "chilled",
                "grilled",
                "shawarma",
                "500ml",
                "75cl",
                "meenah",
                "signature",
            )
        ]
        matched = item_lower in lower
        if not matched and keywords:
            if item["category"].lower() == "shawarma":
                matched = "shawarma" in lower and any(k in lower for k in keywords)
            else:
                matched = any(k in lower for k in keywords if len(k) >= 4)

        if matched and item["id"] not in matched_ids:
            matched_ids.add(item["id"])
            qty = 1
            num_pat = "|".join(WORD_NUMBERS.keys())
            for token in [item_lower, *keywords]:
                m = re.search(
                    rf"\b(\d+|{num_pat})\s*(?:x\s*)?(?:\w+\s+){{0,2}}{re.escape(token)}\b",
                    lower,
                )
                if m:
                    raw_q = m.group(1)
                    qty = int(raw_q) if raw_q.isdigit() else WORD_NUMBERS.get(raw_q, 1)
                    break

            mods: list[AIExtractedModifier] = []
            seen_single_groups: set[str] = set()
            for mod in catalog.get("modifiers", []):
                if mod.get("applicable_category") and mod["applicable_category"] != item["category"]:
                    continue
                mod_lower = mod["name"].lower()
                mod_hit = (
                    mod_lower in lower
                    or ("cheese" in mod_lower and "cheese" in lower)
                    or ("sausage" in mod_lower and "sausage" in lower)
                    or (mod_lower == "extra spicy" and "extra spicy" in lower)
                    or (mod_lower == "spicy" and "spicy" in lower and "extra spicy" not in lower)
                    or (mod_lower == "mild" and ("mild" in lower or "no pepper" in lower))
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
                    special_instructions=special_instructions if item["category"].lower() == "shawarma" else None,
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


def extract_whatsapp_order(
    raw_message: str,
    catalog: dict[str, Any],
    *,
    conversation_history: list[str] | None = None,
) -> AIExtractionOutcome:
    """Call configured LLM provider if API key is present; otherwise run deterministic fallback."""
    started = time.perf_counter()
    context_count = len(conversation_history or [])

    if _has_real_api_key():
        provider = (settings.AI_PROVIDER or "gemini").lower()
        user_prompt = _format_conversation_input(raw_message, conversation_history)
        try:
            if provider == "openai":
                raw_json = _call_openai(user_prompt, catalog)
            else:
                raw_json = _call_gemini(user_prompt, catalog)
            parsed = AIExtractionResult.model_validate(raw_json)
            latency_ms = round((time.perf_counter() - started) * 1000, 1)
            return AIExtractionOutcome(
                result=parsed,
                meta={
                    "mode": "llm",
                    "provider": provider,
                    "model": settings.AI_MODEL_NAME,
                    "latency_ms": latency_ms,
                    "context_message_count": context_count,
                },
            )
        except Exception as exc:
            latency_ms = round((time.perf_counter() - started) * 1000, 1)
            err_type = type(exc).__name__
            # Never log raw exception URLs that might contain query API keys
            err_detail = str(exc).split("?key=")[0][:240]
            logger.warning("AI extraction failed (%s via %s): %s", err_type, provider, err_detail)
            return AIExtractionOutcome(
                result=AIExtractionResult(
                    intent="other",
                    confidence_score=0.0,
                    needs_human_review=True,
                    missing_fields=["llm_error"],
                ),
                meta={
                    "mode": "llm_error",
                    "provider": provider,
                    "model": settings.AI_MODEL_NAME,
                    "latency_ms": latency_ms,
                    "context_message_count": context_count,
                    "error_type": err_type,
                    "error_detail": err_detail,
                },
            )

    parsed = _deterministic_extract(raw_message, catalog, conversation_history=conversation_history)
    latency_ms = round((time.perf_counter() - started) * 1000, 1)
    return AIExtractionOutcome(
        result=parsed,
        meta={
            "mode": "fallback",
            "provider": "deterministic",
            "model": "rule-based-fallback",
            "latency_ms": latency_ms,
            "context_message_count": context_count,
        },
    )
