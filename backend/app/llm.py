import json
import re
import httpx
from pydantic import ValidationError

from app.config import settings
from app.schemas import ExtractedActionItem, ExtractionResult


SYSTEM_PROMPT = """You are a strict note-extraction assistant.
Given messy meeting notes, voice transcripts, or study notes, return ONLY valid JSON matching this exact schema:
{
  "summary": "1-2 sentence concise summary of the note.",
  "action_items": [
    {
      "task": "clear, actionable task description",
      "owner": "person's name if explicitly stated, otherwise null",
      "due_date": "date/time/phrase if explicitly stated, otherwise null",
      "priority": "high" | "medium" | "low"
    }
  ]
}
Rules:
- Do NOT invent owners or due dates that are not in the text. Use null.
- Return raw JSON only (no markdown fences, no commentary).
"""


def _fallback_extract(raw_text: str, reason: str) -> ExtractionResult:
    """Deterministic fallback so the app still works without a key or on bad LLM output."""
    lines = [line.strip(" -•*\t") for line in raw_text.splitlines() if line.strip()]
    summary = lines[0][:220] if lines else "No summary available."
    items: list[ExtractedActionItem] = []

    for line in lines:
        if len(line) < 6:
            continue
        lower = line.lower()
        priority = "high" if any(k in lower for k in ("urgent", "asap", "high priority", "tonight", "tomorrow")) else (
            "low" if "optional" in lower else "medium"
        )
        items.append(ExtractedActionItem(task=line[:240], owner=None, due_date=None, priority=priority))

    return ExtractionResult(
        summary=summary,
        action_items=items[:10],
        used_fallback=True,
        warning=reason,
    )


def _strip_code_fences(text: str) -> str:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def extract_from_note(raw_text: str) -> ExtractionResult:
    api_key = settings.llm_api_key.strip()
    if not api_key or api_key == "your_api_key_here":
        return _fallback_extract(
            raw_text,
            "LLM_API_KEY is not configured in .env; used rule-based fallback extractor.",
        )

    url = (
        f"[https://generativelanguage.googleapis.com/v1beta/models/](https://generativelanguage.googleapis.com/v1beta/models/)"
        f"{settings.llm_model}:generateContent?key={api_key}"
    )
    payload = {
        "system_instruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"parts": [{"text": raw_text}]}],
        "generationConfig": {
            "temperature": 0.1,
            "responseMimeType": "application/json",
        },
    }

    try:
        with httpx.Client(timeout=25.0) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()

        raw_output = data["candidates"][0]["content"]["parts"][0]["text"]
        cleaned = _strip_code_fences(raw_output)
        parsed = json.loads(cleaned)
        return ExtractionResult.model_validate(parsed)
    except (httpx.HTTPError, KeyError, IndexError, json.JSONDecodeError, ValidationError) as exc:
        return _fallback_extract(raw_text, f"AI extraction failed ({type(exc).__name__}); used fallback.")
