from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

APP_ROOT = Path(__file__).resolve().parents[1]
load_dotenv(APP_ROOT / ".env")


@dataclass(frozen=True, slots=True)
class Settings:
    data_dir: Path
    max_upload_bytes: int
    llm_provider: str
    llm_model: str
    llm_api_key: str
    llm_base_url: str
    llm_timeout_seconds: int

    @property
    def database_url(self) -> str:
        return f"sqlite:///{(self.data_dir / 'cctp_analyzer.db').as_posix()}"

    @property
    def documents_dir(self) -> Path:
        return self.data_dir / "documents"

    @property
    def exports_dir(self) -> Path:
        return self.data_dir / "exports"


def get_settings() -> Settings:
    configured_data_dir = Path(os.getenv("CCTP_DATA_DIR", "data"))
    data_dir = (
        configured_data_dir
        if configured_data_dir.is_absolute()
        else APP_ROOT / configured_data_dir
    )
    max_upload_mb = int(os.getenv("CCTP_MAX_UPLOAD_MB", "25"))
    timeout = int(os.getenv("CCTP_LLM_TIMEOUT_SECONDS", "60"))
    if max_upload_mb < 1:
        raise ValueError("CCTP_MAX_UPLOAD_MB must be greater than zero.")
    if timeout < 1:
        raise ValueError("CCTP_LLM_TIMEOUT_SECONDS must be greater than zero.")
    return Settings(
        data_dir=data_dir.resolve(),
        max_upload_bytes=max_upload_mb * 1024 * 1024,
        llm_provider=os.getenv("CCTP_LLM_PROVIDER", "").strip().lower(),
        llm_model=os.getenv("CCTP_LLM_MODEL", "").strip(),
        llm_api_key=os.getenv("CCTP_LLM_API_KEY", "").strip(),
        llm_base_url=os.getenv("CCTP_LLM_BASE_URL", "").strip(),
        llm_timeout_seconds=timeout,
    )
