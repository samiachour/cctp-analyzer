from __future__ import annotations

from typing import Protocol


class LLMProviderError(RuntimeError):
    """A provider is unavailable or returned an unusable response."""


class LLMProvider(Protocol):
    name: str
    model: str

    def generate_json(self, system_prompt: str, user_prompt: str) -> dict[str, object]:
        """Return a parsed JSON object from the configured model."""
