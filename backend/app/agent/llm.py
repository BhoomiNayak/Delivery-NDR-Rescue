"""
Language model client — Gemini (google-generativeai).
Free tier: gemini-2.0-flash-lite at 15 RPM / 1 M TPM.

Design constraints:
- Sends ONLY redacted text. No PII enters the API call.
- Returns schema-validated ModelOutput or None on any failure.
- Token usage logged (counts only, never text).
- Falls back to None → orchestrator escalates to human desk.
"""
from __future__ import annotations
import json
import logging
from typing import Any

from pydantic import ValidationError

from ..config import get_settings
from .schemas import ModelOutput
from .local import positive, language

logger = logging.getLogger(__name__)

SYSTEM_INSTRUCTION = """You are an intent classifier for a parcel delivery chatbot.
The customer message has had phone numbers replaced with [PHONE_N] and pincodes with [PIN_N].

Respond ONLY with a single JSON object — no markdown, no extra text — matching:
{
  "intent": "confirm"|"reschedule"|"address"|"prepaid"|"rto"|"stop"|"negation"|"clarify"|"abuse"|"refund_demand"|"off_topic"|"unknown",
  "language": "en"|"hinglish"|"hi"|"ta",
  "day_offset": 0|1|2|3|null,
  "slot": "morning"|"afternoon"|"evening"|null,
  "line1_ph": "<placeholder or null>",
  "landmark_ph": "<placeholder or null>",
  "city_ph": "<placeholder or null>",
  "pincode_ph": "<placeholder or null>",
  "confirmed": true|false,
  "has_correction": true|false,
  "clarification_question": "<string or null>"
}

Rules:
- "negation" = explicit refusal of a proposed action ("cancel mat karna", "no don't")
- "confirm" = clear agreement to a proposed action ("yes", "haan", "theek hai")
- day offsets: "aaj"/"today"=0, "kal"/"tomorrow"=1, "parso"=2, "3 din baad"=3
- slots: "subah"/"morning"=morning, "dopahar"/"afternoon"=afternoon, "shaam"/"evening"=evening
- For addresses return placeholder tokens exactly as they appear in the message
- Hinglish = Roman-script Hindi mixed with English → language="hinglish"
- Never invent dates, addresses or pincodes not present in the message
"""


def _build_gemini_client():
    """Lazy-import and configure the Gemini client."""
    import google.generativeai as genai
    settings = get_settings()
    genai.configure(api_key=settings.model_api_key)
    model_name = settings.model_name or "gemini-2.0-flash-lite"
    return genai.GenerativeModel(
        model_name=model_name,
        system_instruction=SYSTEM_INSTRUCTION,
        generation_config={
            "response_mime_type": "application/json",
            "temperature": 0,
            "max_output_tokens": 300,
        },
    )


async def classify_intent(
    redacted_text: str,
    conversation_context: str = "",
) -> ModelOutput | None:
    """
    Classify intent using Gemini. Returns None on any failure.
    The caller must not pass raw PII — only redacted text.
    """
    if positive(redacted_text):
        prior = conversation_context.rsplit("language: ", 1)[-1]
        lang = language(redacted_text, prior if prior in ("en","hi","ta","hinglish") else "en")
        return ModelOutput(intent="confirm", language=lang, confirmed=True)
    settings = get_settings()
    if not settings.model_api_key:
        logger.warning("MODEL_API_KEY not set; skipping LLM call")
        return None

    prompt_parts: list[str] = []
    if conversation_context:
        prompt_parts.append(f"Previous context:\n{conversation_context}\n")
    prompt_parts.append(f"Customer message:\n{redacted_text}")
    prompt = "\n".join(prompt_parts)

    try:
        import asyncio
        model = _build_gemini_client()
        # google-generativeai sync API — run in thread to avoid blocking event loop
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(None, lambda: model.generate_content(prompt, request_options={"timeout": 12, "retry": None}))

        raw = response.text.strip()
        # Strip markdown fences if the model adds them despite mime type
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()

        data = json.loads(raw)
        output = ModelOutput(**data)

        # Log token counts only
        usage = getattr(response, "usage_metadata", None)
        if usage:
            output.tokens_in = getattr(usage, "prompt_token_count", 0) or 0
            output.tokens_out = getattr(usage, "candidates_token_count", 0) or 0
            logger.info(
                "Gemini intent=%s lang=%s tokens_in=%d tokens_out=%d",
                output.intent, output.language,
                output.tokens_in, output.tokens_out,
            )
        else:
            logger.info("Gemini intent=%s lang=%s", output.intent, output.language)

        return output

    except (ValidationError, json.JSONDecodeError) as exc:
        logger.warning("Gemini output invalid: %s", type(exc).__name__)
        return None
    except Exception as exc:
        logger.error("Gemini call failed: %s", type(exc).__name__)
        return None
