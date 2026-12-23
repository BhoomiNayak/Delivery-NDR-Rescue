"""
Language model client.
- Sends only redacted input.
- Returns schema-validated ModelOutput.
- Falls back to safe handling on failure.
"""
from __future__ import annotations
import json
import logging
from typing import Any

from openai import AsyncOpenAI
from pydantic import ValidationError

from ..config import get_settings
from .schemas import ModelOutput

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """You are an intent classifier for a parcel delivery chatbot.
Analyze the customer's message (which has had phone numbers and pincodes replaced with placeholders like [PHONE_1] and [PIN_1]).
Respond ONLY with valid JSON matching this schema:
{
  "intent": one of: confirm|reschedule|address|prepaid|rto|stop|negation|clarify|abuse|refund_demand|off_topic|unknown,
  "language": one of: en|hinglish|hi|ta,
  "day_offset": integer 0-3 or null,
  "slot": "morning"|"afternoon"|"evening" or null,
  "line1_ph": placeholder string or null,
  "landmark_ph": placeholder string or null,
  "city_ph": placeholder string or null,
  "pincode_ph": placeholder string or null,
  "confirmed": boolean,
  "has_correction": boolean,
  "clarification_question": string or null
}

Rules:
- "negation" means explicit refusal of a proposed action (e.g. "cancel mat karna", "no don't do that")
- "confirm" means explicit agreement to a proposed action
- Extract day offsets: "aaj"=0, "kal"=1, "parso"=2, "3 din baad"=3
- Extract slot: "subah"/"morning"=morning, "dopahar"/"afternoon"=afternoon, "shaam"/"evening"=evening
- For addresses, return the placeholder tokens as-is (e.g. "[PIN_1]", "[LINE1...]")
- Never invent addresses or dates
- If the message is Hinglish (Roman-script Hindi mixed with English), set language="hinglish"
"""


async def classify_intent(
    redacted_text: str,
    conversation_context: str = "",
    model: str | None = None,
) -> ModelOutput | None:
    """
    Returns None on model failure (caller should escalate or use safe fallback).
    Usage: tokens logged but not the text.
    """
    settings = get_settings()
    if not settings.model_api_key:
        logger.warning("No model API key configured; returning None intent")
        return None

    client = AsyncOpenAI(api_key=settings.model_api_key)
    model_name = model or settings.model_name
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
    ]
    if conversation_context:
        messages.append({"role": "user", "content": f"Previous context:\n{conversation_context}"})
    messages.append({"role": "user", "content": f"Customer message:\n{redacted_text}"})

    try:
        resp = await client.chat.completions.create(
            model=model_name,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0,
            max_tokens=512,
        )
        raw = resp.choices[0].message.content
        data = json.loads(raw)
        output = ModelOutput(**data)
        # Log usage only (no text)
        logger.info(
            "LLM intent=%s lang=%s tokens=%d/%d",
            output.intent,
            output.language,
            resp.usage.prompt_tokens if resp.usage else 0,
            resp.usage.completion_tokens if resp.usage else 0,
        )
        return output
    except (ValidationError, json.JSONDecodeError) as exc:
        logger.warning("LLM output invalid: %s", exc)
        return None
    except Exception as exc:
        logger.error("LLM call failed: %s", exc)
        return None
