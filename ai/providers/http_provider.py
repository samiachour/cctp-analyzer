from __future__ import annotations

import json
import logging
import re
from typing import Any

import requests

from ai.base import LLMProviderError
from core.config import Settings

logger = logging.getLogger(__name__)


class OpenAICompatibleProvider:
    def __init__(
        self,
        *,
        name: str,
        model: str,
        endpoint: str,
        api_key: str,
        timeout: int,
    ) -> None:
        self.name = name
        self.model = model
        self.endpoint = endpoint.rstrip("/")
        self.api_key = api_key
        self.timeout = timeout

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, object]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        try:
            response = requests.post(
                self.endpoint,
                headers=headers,
                json={
                    "model": self.model,
                    "temperature": 0,
                    "response_format": {"type": "json_object"},
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
            payload: Any = response.json()
            content = payload["choices"][0]["message"]["content"]
        except requests.HTTPError as exc:
            if exc.response is not None and exc.response.status_code == 429:
                raise LLMProviderError(
                    "Le fournisseur IA a atteint sa limite de requêtes. "
                    "Réessayez plus tard."
                ) from exc
            logger.warning("OpenAI-compatible provider returned an HTTP error")
            raise LLMProviderError(
                "Le fournisseur IA a refusé la requête."
            ) from exc
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
            logger.warning("OpenAI-compatible provider request failed: %s", type(exc).__name__)
            raise LLMProviderError(
                "Le fournisseur LLM n’a pas répondu avec un résultat exploitable."
            ) from exc
        return _parse_json_object(content)


class GeminiProvider:
    def __init__(self, *, model: str, api_key: str, timeout: int) -> None:
        self.name = "gemini"
        self.model = model
        self.api_key = api_key
        self.timeout = timeout
        self.endpoint = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent"
        )

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, object]:
        try:
            response = requests.post(
                self.endpoint,
                headers={
                    "Content-Type": "application/json",
                    "x-goog-api-key": self.api_key,
                },
                json={
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": 0,
                        "responseMimeType": "application/json",
                    },
                },
                timeout=self.timeout,
            )
            response.raise_for_status()
            payload: Any = response.json()
            content = payload["candidates"][0]["content"]["parts"][0]["text"]
        except requests.HTTPError as exc:
            if exc.response is not None and exc.response.status_code == 429:
                raise LLMProviderError(
                    "Gemini a atteint sa limite de requêtes. Réessayez plus tard."
                ) from exc
            logger.warning("Gemini returned an HTTP error")
            raise LLMProviderError("Gemini a refusé la requête.") from exc
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError) as exc:
            logger.warning("Gemini request failed: %s", type(exc).__name__)
            raise LLMProviderError(
                "Gemini n’a pas répondu avec un résultat exploitable."
            ) from exc
        return _parse_json_object(content)


def _parse_json_object(content: object) -> dict[str, object]:
    if not isinstance(content, str):
        raise LLMProviderError("La réponse du fournisseur n’est pas du texte JSON.")
    candidate = content.strip()
    if candidate.startswith("```"):
        candidate = re.sub(r"^```(?:json)?\s*|\s*```$", "", candidate, flags=re.I)
    try:
        parsed = json.loads(candidate)
    except json.JSONDecodeError as exc:
        raise LLMProviderError("La réponse du fournisseur n’est pas un JSON valide.") from exc
    if not isinstance(parsed, dict):
        raise LLMProviderError("La réponse du fournisseur doit être un objet JSON.")
    return parsed


def create_provider(settings: Settings) -> OpenAICompatibleProvider | GeminiProvider:
    provider_name = settings.llm_provider
    if not provider_name:
        raise LLMProviderError(
            "Aucun fournisseur IA n’est configuré. Renseignez CCTP_LLM_PROVIDER."
        )
    if not settings.llm_model:
        raise LLMProviderError("Renseignez CCTP_LLM_MODEL dans le fichier .env.")
    if provider_name == "gemini":
        if not settings.llm_api_key:
            raise LLMProviderError("La clé CCTP_LLM_API_KEY est requise pour Gemini.")
        return GeminiProvider(
            model=settings.llm_model,
            api_key=settings.llm_api_key,
            timeout=settings.llm_timeout_seconds,
        )
    if provider_name not in {"openai", "ollama", "openai-compatible"}:
        raise LLMProviderError(
            "Fournisseur inconnu. Choisissez openai, gemini, ollama ou openai-compatible."
        )
    if provider_name == "openai" and not settings.llm_api_key:
        raise LLMProviderError("La clé CCTP_LLM_API_KEY est requise pour OpenAI.")
    if provider_name == "openai-compatible" and not settings.llm_base_url:
        raise LLMProviderError(
            "CCTP_LLM_BASE_URL est requis pour openai-compatible."
        )
    default_url = (
        "http://localhost:11434/v1/chat/completions"
        if provider_name == "ollama"
        else "https://api.openai.com/v1/chat/completions"
    )
    endpoint = settings.llm_base_url or default_url
    if not endpoint.endswith("/chat/completions"):
        endpoint = (
            f"{endpoint}/chat/completions"
            if endpoint.endswith("/v1")
            else f"{endpoint}/v1/chat/completions"
        )
    return OpenAICompatibleProvider(
        name=provider_name,
        model=settings.llm_model,
        endpoint=endpoint,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout_seconds,
    )
