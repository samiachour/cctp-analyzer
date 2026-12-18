from pathlib import Path

import pytest

from ai.base import LLMProviderError
from ai.providers.http_provider import _parse_json_object, create_provider
from core.config import Settings


def build_settings(
    provider: str, *, base_url: str = "", api_key: str = ""
) -> Settings:
    return Settings(
        data_dir=Path("data"),
        max_upload_bytes=1024,
        llm_provider=provider,
        llm_model="test-model",
        llm_api_key=api_key,
        llm_base_url=base_url,
        llm_timeout_seconds=5,
    )


def test_provider_factory_builds_local_openai_compatible_endpoint() -> None:
    provider = create_provider(
        build_settings("ollama", base_url="http://localhost:11434/v1")
    )

    assert provider.endpoint == "http://localhost:11434/v1/chat/completions"


def test_provider_factory_requires_explicit_compatible_endpoint() -> None:
    with pytest.raises(LLMProviderError, match="BASE_URL"):
        create_provider(build_settings("openai-compatible"))


def test_provider_response_parser_accepts_only_json_objects() -> None:
    assert _parse_json_object('{"items": []}') == {"items": []}
    with pytest.raises(LLMProviderError):
        _parse_json_object("not JSON")
    with pytest.raises(LLMProviderError):
        _parse_json_object("[]")
