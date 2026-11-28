"""Hybrid AI adapters for OpenAI-compatible cloud and local endpoints.

The provider only drafts structured JSON. Callers must parse and validate the result before
accepting it as an engineering design.
"""
from __future__ import annotations

import json
import os
import re
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


SYSTEM_PROMPT = """You are an electronics design assistant. Return only one JSON object matching
this schema: {name, metadata, board:{width_mm,height_mm,layers,thickness_mm,copper_weight_oz},
components:[{reference,value,footprint,manufacturer,mpn,datasheet,x_mm,y_mm,rotation_deg,side,
pins:[{number,name,electrical_type,required}]}],nets:[{name,net_class,nodes:[{ref,pin}]}]}.
Never invent datasheet URLs or claim an unverified part is electrically safe. If a value is unknown,
write it in metadata.assumptions. Every net node must reference a declared component and pin.
Include all power and ground connections. Output JSON only."""


class AIProviderError(RuntimeError):
    """Raised when an AI endpoint cannot return a usable design draft."""


def _extract_json(content: str) -> dict:
    text = content.strip()
    text = re.sub(r"^\`\`\`(?:json)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*\`\`\`$", "", text)
    try:
        value = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AIProviderError(f"AI response was not valid JSON: {exc}") from exc
    if not isinstance(value, dict):
        raise AIProviderError("AI response must be a JSON object")
    return value


def draft_design(prompt: str, *, provider: str | None = None) -> dict:
    """Ask a local or cloud OpenAI-compatible endpoint for a design JSON draft.

    Environment:
      PCB_AI_PROVIDER: 'local' or 'cloud' (default: local)
      PCB_AI_BASE_URL: endpoint base (default: http://localhost:11434/v1)
      PCB_AI_MODEL: model name (default: qwen2.5-coder:7b)
      PCB_AI_API_KEY: optional API key for hosted endpoints
    """
    selected = (provider or os.getenv("PCB_AI_PROVIDER", "local")).lower()
    if selected not in {"local", "cloud"}:
        raise AIProviderError("provider must be 'local' or 'cloud'")
    default_url = "http://localhost:11434/v1" if selected == "local" else "https://api.openai.com/v1"
    base_url = os.getenv("PCB_AI_BASE_URL", default_url).rstrip("/")
    model = os.getenv("PCB_AI_MODEL", "qwen2.5-coder:7b" if selected == "local" else "gpt-4o-mini")
    api_key = os.getenv("PCB_AI_API_KEY", "")
    if selected == "cloud" and not api_key:
        raise AIProviderError("Set PCB_AI_API_KEY before using the cloud provider")

    payload = {
        "model": model,
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    request = Request(
        f"{base_url}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise AIProviderError(f"{selected} AI request failed: {exc}") from exc
    try:
        content = result["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise AIProviderError("AI endpoint returned an unexpected response shape") from exc
    if not isinstance(content, str):
        raise AIProviderError("AI response content was not text")
    return _extract_json(content)
