"""Gemini çağrıları için ince sarmalayıcı (google-genai SDK)."""

import json
import re
from functools import lru_cache

from google import genai
from google.genai import types

import config


class LLMError(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _client() -> genai.Client:
    if not config.GEMINI_API_KEY:
        raise LLMError("GEMINI_API_KEY tanımlı değil (.env)")
    return genai.Client(api_key=config.GEMINI_API_KEY)


def generate_text(prompt: str, system: str = None, temperature: float = 0.9) -> str:
    resp = _client().models.generate_content(
        model=config.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(system_instruction=system, temperature=temperature),
    )
    if not resp.text:
        raise LLMError("Gemini boş yanıt döndü")
    return resp.text.strip()


def generate_json(prompt: str, system: str = None, temperature: float = 0.4):
    resp = _client().models.generate_content(
        model=config.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            response_mime_type="application/json",
        ),
    )
    return parse_json(resp.text or "")


def parse_json(text: str):
    text = text.strip()
    # Model bazen ```json ... ``` bloğu içinde döner.
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError as e:
        raise LLMError(f"Gemini geçersiz JSON döndü: {e}: {text[:200]}") from e
