from __future__ import annotations

import streamlit as st

from core.database import SessionLocal
from models.user import User


def require_user() -> User:
    user_id = st.session_state.get("user_id")
    if not isinstance(user_id, int):
        st.info("Connectez-vous depuis la page d’accueil pour continuer.")
        st.stop()
    with SessionLocal() as session:
        user = session.get(User, user_id)
        if user is None:
            st.session_state.clear()
            st.warning("Votre session a expiré. Veuillez vous reconnecter.")
            st.stop()
        return user


def render_sidebar(user: User) -> None:
    st.sidebar.caption(f"Connecté : {user.email}")
    if st.sidebar.button("Se déconnecter", use_container_width=True):
        st.session_state.clear()
        st.rerun()
