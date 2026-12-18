from __future__ import annotations

import streamlit as st

from core.database import SessionLocal
from document_processing.extractors import DocumentExtractionError
from document_processing.validators import InvalidDocumentError
from repositories.projects import ProjectRepository
from services.document_service import (
    ProjectAccessError,
    delete_document,
    upload_document,
)
from services.project_service import ProjectNotFoundError, create_project, delete_project
from utils.ui import render_sidebar, require_user


st.set_page_config(page_title="Projets et documents", page_icon="📂", layout="wide")
user = require_user()
render_sidebar(user)
st.title("Projets et documents")

with st.expander("Créer un projet", expanded=False):
    with st.form("create_project"):
        name = st.text_input("Nom du projet *")
        client = st.text_input("Maître d’ouvrage / client")
        market_reference = st.text_input("Référence du marché")
        description = st.text_area("Description")
        create = st.form_submit_button("Créer le projet", type="primary")
    if create:
        try:
            with SessionLocal() as session:
                create_project(
                    session,
                    user.id,
                    name=name,
                    client=client,
                    market_reference=market_reference,
                    description=description,
                )
            st.success("Projet créé.")
            st.rerun()
        except ValueError as exc:
            st.error(str(exc))

search = st.text_input("Rechercher par nom, client ou référence")
with SessionLocal() as session:
    projects = ProjectRepository(session).list_for_owner(user.id, search)

if not projects:
    st.info("Aucun projet trouvé. Créez un projet pour commencer.")
    st.stop()

project_labels = {
    project.id: f"{project.name} — {project.client or 'Client non renseigné'}"
    for project in projects
}
selected_project_id = st.selectbox(
    "Projet",
    options=list(project_labels),
    format_func=lambda project_id: project_labels[project_id],
)

with SessionLocal() as session:
    project = ProjectRepository(session).get_for_owner(selected_project_id, user.id)
    if project is None:
        st.error("Le projet sélectionné n’est plus disponible.")
        st.stop()
    project_data = {
        "id": project.id,
        "name": project.name,
        "client": project.client or "",
        "reference": project.market_reference or "",
        "description": project.description or "",
        "documents": [
            {
                "id": document.id,
                "name": document.original_name,
                "role": document.role,
                "status": document.extraction_status,
                "scanned": document.scanned,
                "error": document.error_message,
                "text": document.extracted_text,
            }
            for document in project.documents
        ],
    }

with st.expander("Modifier les informations du projet"):
    with st.form(f"edit_project_{project_data['id']}"):
        edited_name = st.text_input("Nom", value=project_data["name"])
        edited_client = st.text_input("Client", value=project_data["client"])
        edited_reference = st.text_input(
            "Référence du marché", value=project_data["reference"]
        )
        edited_description = st.text_area(
            "Description", value=project_data["description"]
        )
        save_project = st.form_submit_button("Enregistrer les modifications")
    if save_project:
        if not edited_name.strip():
            st.error("Le nom du projet est obligatoire.")
        else:
            with SessionLocal() as session:
                owned_project = ProjectRepository(session).get_for_owner(
                    selected_project_id, user.id
                )
                if owned_project is None:
                    st.error("Projet introuvable.")
                else:
                    ProjectRepository(session).update(
                        owned_project,
                        name=edited_name,
                        client=edited_client,
                        market_reference=edited_reference,
                        description=edited_description,
                    )
                    st.success("Projet modifié.")
                    st.rerun()

st.subheader("Importer des documents")
st.caption(
    "Les PDF et DOCX sont conservés dans le stockage local. Les documents scannés "
    "sont détectés, mais l’OCR n’est pas encore activé."
)
uploaded_files = st.file_uploader(
    "Choisir un ou plusieurs documents",
    type=["pdf", "docx"],
    accept_multiple_files=True,
    key=f"upload_{selected_project_id}",
)
role = st.selectbox(
    "Type de document", options=["cctp", "offer", "reference"],
    format_func=lambda value: {
        "cctp": "CCTP",
        "offer": "Offre technique",
        "reference": "Référentiel",
    }[value],
)
if st.button("Importer les fichiers", disabled=not uploaded_files):
    for uploaded_file in uploaded_files or []:
        try:
            with SessionLocal() as session:
                result = upload_document(
                    session,
                    user.id,
                    selected_project_id,
                    uploaded_file.name,
                    uploaded_file.getvalue(),
                    role=role,
                )
            if result.scanned:
                st.warning(
                    f"{uploaded_file.name} : fichier importé, mais un OCR est requis "
                    "pour exploiter le texte."
                )
            else:
                st.success(f"{uploaded_file.name} : importé et extrait.")
        except (
            DocumentExtractionError,
            InvalidDocumentError,
            ProjectAccessError,
            ValueError,
            OSError,
        ) as exc:
            st.error(f"{uploaded_file.name} : {exc}")
    st.rerun()

st.subheader("Documents du projet")
if not project_data["documents"]:
    st.info("Aucun document importé.")
for document in project_data["documents"]:
    with st.expander(
        f"{document['name']} — {document['role']} — {document['status']}"
    ):
        if document["error"]:
            st.error(document["error"])
        if document["scanned"]:
            st.warning("Document probablement scanné : le texte peut être incomplet.")
        if document["text"]:
            st.text_area(
                "Texte extrait (aperçu)",
                value=document["text"][:5000],
                height=180,
                disabled=True,
                key=f"preview_{document['id']}",
            )
        if st.button("Supprimer le document", key=f"delete_doc_{document['id']}"):
            try:
                with SessionLocal() as session:
                    delete_document(session, user.id, document["id"])
                st.success("Document supprimé.")
                st.rerun()
            except (ProjectAccessError, OSError) as exc:
                st.error(f"Suppression incomplète : {exc}")

with st.expander("Zone de suppression du projet"):
    st.warning("La suppression efface également les documents et analyses associés.")
    confirm_delete = st.checkbox(
        "Je confirme la suppression définitive", key=f"confirm_{selected_project_id}"
    )
    if st.button(
        "Supprimer ce projet",
        disabled=not confirm_delete,
        type="primary",
        key=f"delete_project_{selected_project_id}",
    ):
        try:
            with SessionLocal() as session:
                delete_project(session, user.id, selected_project_id)
            st.success("Projet supprimé.")
            st.rerun()
        except (ProjectNotFoundError, OSError, RuntimeError) as exc:
            st.error(f"Le projet a pu être supprimé, mais le nettoyage a échoué : {exc}")
