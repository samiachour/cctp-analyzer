from __future__ import annotations

from collections.abc import Iterator

import pymupdf
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from core.database import create_database_engine
from core.config import Settings
from models import Base


@pytest.fixture
def engine() -> Iterator[Engine]:
    test_engine = create_database_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(test_engine)
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with factory() as test_session:
        yield test_session


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path,
        max_upload_bytes=5 * 1024 * 1024,
        llm_provider="",
        llm_model="",
        llm_api_key="",
        llm_base_url="",
        llm_timeout_seconds=5,
    )


@pytest.fixture
def pdf_bytes() -> bytes:
    document = pymupdf.open()
    page = document.new_page()
    page.insert_text((72, 72), "Le titulaire doit respecter les normes applicables.")
    content = document.tobytes()
    document.close()
    return content
