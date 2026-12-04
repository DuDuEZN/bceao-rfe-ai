"""Client LLM unifié — API compatible OpenAI (Ollama, vLLM, LM Studio, Mistral, OpenAI...).

Retourne toujours `None` en cas d'indisponibilité : l'application reste 100 %
fonctionnelle en mode déterministe (règles métier + corpus RAG) sans LLM.
"""
from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


def chat_complete(
    messages: list[dict[str, Any]],
    json_mode: bool = False,
    max_tokens: int = 1600,
) -> str | None:
    """Appelle /chat/completions ; retourne le contenu texte ou None en cas d'échec."""
    if not settings.llm_enabled:
        return None
    payload: dict[str, Any] = {
        "model": settings.llm_model,
        "messages": messages,
        "temperature": settings.llm_temperature,
        "max_tokens": max_tokens,
        "stream": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"}
    try:
        response = httpx.post(
            f"{settings.llm_api_base.rstrip('/')}/chat/completions",
            json=payload,
            headers=headers,
            timeout=settings.llm_timeout_s,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        return content.strip() if isinstance(content, str) else None
    except Exception as exc:  # noqa: BLE001 — tout échec LLM doit être non bloquant
        logger.warning("LLM indisponible (%s) : réponse déterministe utilisée", exc)
        return None


def parse_json_response(raw: str | None) -> dict[str, Any] | None:
    """Extrait un objet JSON d'une réponse LLM (gère les blocs ```json)."""
    if not raw:
        return None
    text = raw.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
        text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start : end + 1])
            except json.JSONDecodeError:
                return None
    return None
