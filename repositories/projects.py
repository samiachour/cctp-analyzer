from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from models.project import Project


class ProjectRepository:
    def __init__(self, session: Session) -> None:
        self.session = session

    def list_for_owner(self, owner_id: int, query: str = "") -> list[Project]:
        statement = (
            select(Project)
            .where(Project.owner_id == owner_id)
            .options(selectinload(Project.documents), selectinload(Project.analyses))
            .order_by(Project.updated_at.desc())
        )
        if query.strip():
            pattern = f"%{query.strip()}%"
            statement = statement.where(
                Project.name.ilike(pattern)
                | Project.client.ilike(pattern)
                | Project.market_reference.ilike(pattern)
            )
        return list(self.session.scalars(statement).unique())

    def get_for_owner(self, project_id: int, owner_id: int) -> Project | None:
        statement = (
            select(Project)
            .where(Project.id == project_id, Project.owner_id == owner_id)
            .options(selectinload(Project.documents), selectinload(Project.analyses))
        )
        return self.session.scalar(statement)

    def create(
        self,
        owner_id: int,
        name: str,
        client: str | None,
        market_reference: str | None,
        description: str | None,
    ) -> Project:
        project = Project(
            owner_id=owner_id,
            name=name.strip(),
            client=client or None,
            market_reference=market_reference or None,
            description=description or None,
        )
        self.session.add(project)
        self.session.commit()
        self.session.refresh(project)
        return project

    def update(
        self,
        project: Project,
        *,
        name: str,
        client: str | None,
        market_reference: str | None,
        description: str | None,
    ) -> Project:
        project.name = name.strip()
        project.client = client or None
        project.market_reference = market_reference or None
        project.description = description or None
        self.session.commit()
        self.session.refresh(project)
        return project

    def delete(self, project: Project) -> None:
        self.session.delete(project)
        self.session.commit()
