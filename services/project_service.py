from __future__ import annotations

import logging

from core.config import Settings, get_settings
from sqlalchemy.orm import Session

from models.project import Project
from repositories.projects import ProjectRepository

logger = logging.getLogger(__name__)


class ProjectNotFoundError(LookupError):
    pass


def create_project(
    session: Session,
    owner_id: int,
    *,
    name: str,
    client: str | None = None,
    market_reference: str | None = None,
    description: str | None = None,
) -> Project:
    if not name.strip():
        raise ValueError("Le nom du projet est obligatoire.")
    return ProjectRepository(session).create(
        owner_id, name, client, market_reference, description
    )


def delete_project(
    session: Session,
    owner_id: int,
    project_id: int,
    *,
    settings: Settings | None = None,
) -> None:
    settings = settings or get_settings()
    repository = ProjectRepository(session)
    project = repository.get_for_owner(project_id, owner_id)
    if project is None:
        raise ProjectNotFoundError("Projet introuvable.")
    stored_names = [document.storage_name for document in project.documents]
    repository.delete(project)
    documents_dir = settings.documents_dir.resolve()
    for stored_name in stored_names:
        file_path = (documents_dir / stored_name).resolve()
        if file_path.parent != documents_dir:
            raise RuntimeError("Le chemin de stockage du document est invalide.")
        try:
            file_path.unlink(missing_ok=True)
        except OSError:
            logger.exception("Document file cleanup failed after project deletion")
            raise
