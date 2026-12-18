from __future__ import annotations

import hashlib
import logging
import uuid

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.config import Settings, get_settings
from document_processing.extractors import (
    DocumentExtractionError,
    extract_document,
)
from document_processing.validators import validate_document
from models.document import Document, DocumentSection
from repositories.projects import ProjectRepository

logger = logging.getLogger(__name__)
_ALLOWED_ROLES = {"cctp", "offer", "reference"}


class ProjectAccessError(PermissionError):
    pass


def upload_document(
    session: Session,
    owner_id: int,
    project_id: int,
    filename: str,
    content: bytes,
    *,
    role: str = "cctp",
    settings: Settings | None = None,
) -> Document:
    settings = settings or get_settings()
    project = ProjectRepository(session).get_for_owner(project_id, owner_id)
    if project is None:
        raise ProjectAccessError("Projet introuvable ou accès non autorisé.")
    if role not in _ALLOWED_ROLES:
        raise ValueError("Le rôle du document est invalide.")

    clean_name = filename.replace("\\", "/").rsplit("/", maxsplit=1)[-1].strip()
    if not clean_name or len(clean_name) > 255:
        raise ValueError("Le nom du fichier est invalide.")
    file_type = validate_document(clean_name, content, settings.max_upload_bytes)
    storage_name = f"{uuid.uuid4().hex}.{file_type}"
    storage_path = settings.documents_dir / storage_name
    settings.documents_dir.mkdir(parents=True, exist_ok=True)
    with storage_path.open("xb") as file:
        file.write(content)

    document = Document(
        project=project,
        original_name=clean_name,
        storage_name=storage_name,
        file_type=file_type,
        role=role,
        file_size=len(content),
        sha256=hashlib.sha256(content).hexdigest(),
        extraction_status="processing",
    )
    session.add(document)
    try:
        session.commit()
        session.refresh(document)
    except SQLAlchemyError:
        session.rollback()
        storage_path.unlink(missing_ok=True)
        raise

    try:
        result = extract_document(content, file_type)
    except DocumentExtractionError as exc:
        document.extraction_status = "failed"
        document.error_message = str(exc)
        session.commit()
        logger.warning("Text extraction failed for uploaded document %s", document.id)
        raise

    document.extracted_text = result.text
    document.page_count = result.page_count
    document.scanned = result.scanned
    document.extraction_status = "needs_ocr" if result.scanned else "extracted"
    document.sections.extend(
        DocumentSection(
            ordinal=section.ordinal,
            title=section.title,
            page_start=section.page_start,
            page_end=section.page_end,
            text=section.text,
        )
        for section in result.sections
    )
    session.commit()
    session.refresh(document)
    return document


def delete_document(session: Session, owner_id: int, document_id: int) -> None:
    document = session.get(Document, document_id)
    if (
        document is None
        or document.project.owner_id != owner_id
    ):
        raise ProjectAccessError("Document introuvable ou accès non autorisé.")
    storage_path = (get_settings().documents_dir / document.storage_name).resolve()
    if storage_path.parent != get_settings().documents_dir.resolve():
        raise RuntimeError("Le chemin de stockage du document est invalide.")
    session.delete(document)
    session.commit()
    try:
        storage_path.unlink(missing_ok=True)
    except OSError:
        logger.exception("Document file cleanup failed after document deletion")
        raise
