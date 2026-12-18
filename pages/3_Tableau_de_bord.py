from __future__ import annotations

import streamlit as st
from sqlalchemy import func, select

from core.database import SessionLocal
from models.analysis import Analysis, Requirement, Risk
from models.document import Document
from models.project import Project
from utils.ui import render_sidebar, require_user


st.set_page_config(page_title="Tableau de bord", page_icon="📊", layout="wide")
user = require_user()
render_sidebar(user)
st.title("Tableau de bord")

with SessionLocal() as session:
    project_ids = select(Project.id).where(Project.owner_id == user.id)
    projects_count = session.scalar(
        select(func.count()).select_from(Project).where(Project.owner_id == user.id)
    ) or 0
    documents_count = session.scalar(
        select(func.count()).select_from(Document).where(
            Document.project_id.in_(project_ids), Document.role == "cctp"
        )
    ) or 0
    analyses_count = session.scalar(
        select(func.count())
        .select_from(Analysis)
        .join(Project, Project.id == Analysis.project_id)
        .where(Project.owner_id == user.id, Analysis.status == "completed")
    ) or 0
    requirements_count = session.scalar(
        select(func.count())
        .select_from(Requirement)
        .join(Analysis, Analysis.id == Requirement.analysis_id)
        .join(Project, Project.id == Analysis.project_id)
        .where(Project.owner_id == user.id)
    ) or 0
    risks_count = session.scalar(
        select(func.count())
        .select_from(Risk)
        .join(Analysis, Analysis.id == Risk.analysis_id)
        .join(Project, Project.id == Analysis.project_id)
        .where(Project.owner_id == user.id)
    ) or 0
    categories = session.execute(
        select(Requirement.category, func.count(Requirement.id))
        .join(Analysis, Analysis.id == Requirement.analysis_id)
        .join(Project, Project.id == Analysis.project_id)
        .where(Project.owner_id == user.id)
        .group_by(Requirement.category)
        .order_by(func.count(Requirement.id).desc())
    ).all()
    history = session.execute(
        select(
            Analysis.id,
            Project.name,
            Document.original_name,
            Analysis.status,
            Analysis.created_at,
        )
        .join(Project, Project.id == Analysis.project_id)
        .join(Document, Document.id == Analysis.document_id)
        .where(Project.owner_id == user.id)
        .order_by(Analysis.created_at.desc())
        .limit(30)
    ).all()

metric_columns = st.columns(5)
for column, label, value in zip(
    metric_columns,
    ["Projets", "CCTP importés", "Analyses terminées", "Exigences", "Risques"],
    [projects_count, documents_count, analyses_count, requirements_count, risks_count],
    strict=True,
):
    column.metric(label, value)

st.subheader("Répartition des exigences")
if categories:
    st.bar_chart(
        {category: count for category, count in categories},
        horizontal=True,
    )
else:
    st.info("Aucune exigence analysée pour le moment.")

st.subheader("Historique des analyses")
if history:
    st.dataframe(
        [
            {
                "Analyse": item.id,
                "Projet": item.name,
                "Document": item.original_name,
                "Statut": item.status,
                "Date": item.created_at,
            }
            for item in history
        ],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.info("L’historique apparaîtra après la première analyse.")
