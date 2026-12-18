from __future__ import annotations

import json

import streamlit as st

from ai.base import LLMProviderError
from ai.providers.http_provider import create_provider
from core.config import get_settings
from core.database import SessionLocal
from exports.reports import (
    export_analysis_pdf,
    export_requirements_xlsx,
    export_summary_docx,
)
from models.project import Project
from repositories.projects import ProjectRepository
from services.analysis_service import (
    AnalysisInputError,
    analyze_document,
    get_analysis_for_owner,
)
from utils.labels import (
    compliance_status_label,
    requirement_category_label,
    responsible_party_label,
    risk_category_label,
    severity_label,
)
from utils.ui import render_sidebar, require_user


st.set_page_config(page_title="Analyses", page_icon="🔎", layout="wide")
user = require_user()
render_sidebar(user)
st.title("Analyses")

with SessionLocal() as session:
    projects = ProjectRepository(session).list_for_owner(user.id)
if not projects:
    st.info("Créez un projet et importez un CCTP avant de lancer une analyse.")
    st.stop()

project_labels = {project.id: project.name for project in projects}
project_id = st.selectbox(
    "Projet", options=list(project_labels), format_func=lambda key: project_labels[key]
)
with SessionLocal() as session:
    project = ProjectRepository(session).get_for_owner(project_id, user.id)
    if project is None:
        st.error("Projet introuvable.")
        st.stop()
    cctp_docs = [
        document
        for document in project.documents
        if document.role == "cctp"
        and document.extraction_status in {"extracted", "needs_ocr"}
        and document.sections
    ]
    comparison_docs = [
        document
        for document in project.documents
        if document.role in {"offer", "reference"}
        and document.extraction_status in {"extracted", "needs_ocr"}
        and document.sections
    ]
    document_labels = {
        document.id: f"{document.original_name}"
        + (" — OCR requis" if document.scanned else "")
        for document in cctp_docs
    }
    analyses = sorted(project.analyses, key=lambda analysis: analysis.created_at, reverse=True)

if not cctp_docs:
    st.info("Importez un CCTP avec du texte exploitable pour continuer.")
    st.stop()

document_id = st.selectbox(
    "Document CCTP",
    options=list(document_labels),
    format_func=document_labels.get,
)
comparison_labels = {None: "Aucune pièce de comparaison"}
comparison_labels.update(
    {
        document.id: f"{document.original_name} — {document.role}"
        for document in comparison_docs
    }
)
comparison_document_id = st.selectbox(
    "Offre ou référentiel (facultatif)",
    options=list(comparison_labels),
    format_func=lambda key: comparison_labels[key],
)
settings = get_settings()
configured = bool(settings.llm_provider and settings.llm_model)
if configured:
    st.caption(
        f"Fournisseur configuré : {settings.llm_provider} — {settings.llm_model}. "
        "Les clés restent dans le fichier .env."
    )
else:
    st.warning(
        "Aucun fournisseur IA configuré. Copiez .env.example vers .env, choisissez "
        "un fournisseur et configurez son modèle et, si nécessaire, sa clé API."
    )
if st.button("Lancer l’analyse", type="primary", disabled=not configured):
    try:
        provider = create_provider(settings)
        with SessionLocal() as session:
            analysis = analyze_document(
                session,
                user.id,
                project_id,
                document_id,
                provider,
                comparison_document_id=comparison_document_id,
            )
        st.success(f"Analyse n° {analysis.id} terminée.")
        st.rerun()
    except (LLMProviderError, AnalysisInputError) as exc:
        st.error(str(exc))

if analyses:
    analysis_labels = {
        analysis.id: (
            f"Analyse n° {analysis.id} — {analysis.created_at:%Y-%m-%d %H:%M} "
            f"— {analysis.status}"
        )
        for analysis in analyses
    }
    analysis_id = st.selectbox(
        "Historique des analyses",
        options=list(analysis_labels),
        format_func=lambda key: analysis_labels[key],
    )
    with SessionLocal() as session:
        analysis = get_analysis_for_owner(session, user.id, analysis_id)
        if analysis is None:
            st.error("Analyse introuvable.")
            st.stop()
        st.subheader(f"Analyse n° {analysis.id}")
        if analysis.status == "failed":
            st.error(analysis.error_message or "L’analyse a échoué.")
        elif analysis.status == "completed":
            result = json.loads(analysis.result_json)
            warnings = result.get("warnings", [])
            for warning in warnings:
                st.warning(warning)
            if analysis.comparison_document_id is None:
                st.info(
                    "Aucune conformité n’est déclarée : fournissez une offre ou un "
                    "référentiel avant toute comparaison."
                )
            st.markdown("#### Synthèse générale")
            st.write(analysis.summary or "Aucune synthèse exploitable.")

            st.markdown("#### Exigences")
            if analysis.requirements:
                st.dataframe(
                    [
                        {
                            "Catégorie": requirement_category_label(item.category),
                            "Partie responsable": responsible_party_label(
                                item.responsible_party
                            ),
                            "Exigence": item.text,
                            "Page": item.page or "—",
                            "Section": item.section or "—",
                            "Extrait justificatif": item.excerpt,
                            "À vérifier": item.uncertainty or "",
                        }
                        for item in analysis.requirements
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Aucune exigence traçable n’a été retournée.")

            st.markdown("#### Risques et ambiguïtés")
            if analysis.risks:
                st.dataframe(
                    [
                        {
                            "Catégorie": risk_category_label(item.category),
                            "Gravité": severity_label(item.severity),
                            "Description": item.description,
                            "Page": item.page or "—",
                            "Section": item.section or "—",
                            "Extrait justificatif": item.excerpt,
                            "À vérifier": item.uncertainty or "",
                        }
                        for item in analysis.risks
                    ],
                    use_container_width=True,
                    hide_index=True,
                )
            else:
                st.info("Aucun risque traçable n’a été retourné.")

            if analysis.comparison_document_id is not None:
                st.markdown("#### Matrice de conformité")
                st.caption(
                    "Les statuts sont des aides à la revue, pas une validation "
                    "juridique ou technique définitive."
                )
                if analysis.compliance_items:
                    st.dataframe(
                        [
                            {
                                "Statut": compliance_status_label(item.status),
                                "Commentaire": item.comment,
                                "Extrait CCTP": item.cctp_excerpt,
                                "Source CCTP": (
                                    f"Page {item.page}"
                                    if item.page is not None
                                    else "Page non disponible"
                                ),
                                "Section CCTP": item.section or "—",
                                "Extrait de comparaison": item.comparison_excerpt or "",
                                "Source comparaison": (
                                    f"Page {item.comparison_page}"
                                    if item.comparison_page is not None
                                    else "Page non disponible"
                                ),
                                "Section comparaison": (
                                    item.comparison_section or "—"
                                ),
                            }
                            for item in analysis.compliance_items
                        ],
                        use_container_width=True,
                        hide_index=True,
                    )
                else:
                    st.info(
                        "Aucune exigence n’a été extraite : aucune ligne de conformité "
                        "ne peut être créée."
                    )

            left, middle, right = st.columns(3)
            left.download_button(
                "Rapport PDF",
                data=export_analysis_pdf(analysis),
                file_name=f"analyse_cctp_{analysis.id}.pdf",
                mime="application/pdf",
                use_container_width=True,
            )
            middle.download_button(
                "Synthèse Word",
                data=export_summary_docx(analysis),
                file_name=f"synthese_cctp_{analysis.id}.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )
            right.download_button(
                "Grille Excel",
                data=export_requirements_xlsx(analysis),
                file_name=f"grille_cctp_{analysis.id}.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                use_container_width=True,
            )
