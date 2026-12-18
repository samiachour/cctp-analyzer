from __future__ import annotations

import streamlit as st

from core.database import SessionLocal, init_db
from models.user import User
from services.auth_service import authenticate, register_user


@st.cache_resource
def initialize_database() -> None:
    init_db()


st.set_page_config(
    page_title="CCTP Analyzer",
    page_icon="📑",
    layout="wide",
)
initialize_database()

st.title("CCTP Analyzer")
st.caption(
    "Analyse assistée de cahiers des clauses techniques, avec références aux passages source."
)

user_id = st.session_state.get("user_id")
if isinstance(user_id, int):
    with SessionLocal() as session:
        user = session.get(User, user_id)
    if user is not None:
        st.success(f"Connecté en tant que {user.email}.")
        st.info(
            "Utilisez la navigation à gauche pour gérer les projets, importer des documents "
            "ou consulter le tableau de bord."
        )
        if st.button("Se déconnecter"):
            st.session_state.clear()
            st.rerun()
        st.stop()
    st.session_state.clear()

login_tab, register_tab = st.tabs(["Connexion", "Créer un compte"])
with login_tab:
    with st.form("login_form"):
        email = st.text_input("Adresse e-mail")
        password = st.text_input("Mot de passe", type="password")
        submitted = st.form_submit_button("Se connecter", type="primary")
    if submitted:
        with SessionLocal() as session:
            user = authenticate(session, email, password)
            if user is None:
                st.error("Adresse e-mail ou mot de passe incorrect.")
            else:
                st.session_state["user_id"] = user.id
                st.rerun()
with register_tab:
    st.warning(
        "Cette première version fonctionne en mono-instance locale. "
        "Choisissez un mot de passe unique d’au moins 12 caractères."
    )
    with st.form("registration_form"):
        new_email = st.text_input("Adresse e-mail", key="new_email")
        new_password = st.text_input(
            "Mot de passe (12 caractères minimum)",
            type="password",
            key="new_password",
        )
        confirm_password = st.text_input(
            "Confirmer le mot de passe", type="password", key="confirm_password"
        )
        register = st.form_submit_button("Créer le compte", type="primary")
    if register:
        if new_password != confirm_password:
            st.error("Les mots de passe ne correspondent pas.")
        else:
            try:
                with SessionLocal() as session:
                    user = register_user(session, new_email, new_password)
                st.session_state["user_id"] = user.id
                st.rerun()
            except ValueError as exc:
                st.error(str(exc))
