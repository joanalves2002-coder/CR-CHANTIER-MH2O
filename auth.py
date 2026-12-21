"""Connexion et création de compte (adresse mail + mot de passe) via Supabase Auth.

Secrets Streamlit nécessaires :

SUPABASE_URL = "https://xxxx.supabase.co"
SUPABASE_KEY = "clé « anon / public » du projet Supabase"
ALLOWED_EMAIL_DOMAINS = ["mh2o-group.com"]   # seules ces adresses peuvent créer un compte

Supabase stocke les mots de passe de façon chiffrée et envoie le mail de confirmation.
"""
import re

import streamlit as st

MDP_MIN = 10
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _secret(nom, defaut=None):
    try:
        return st.secrets.get(nom, defaut)
    except Exception:
        return defaut


def _client():
    from supabase import create_client

    url, cle = _secret("SUPABASE_URL"), _secret("SUPABASE_KEY")
    if not url or not cle:
        st.error("La connexion n'est pas configurée (SUPABASE_URL et SUPABASE_KEY manquent dans les secrets).")
        st.stop()
    return create_client(url, cle)


def _domaine_autorise(email: str) -> bool:
    domaines = _secret("ALLOWED_EMAIL_DOMAINS", [])
    if isinstance(domaines, str):
        domaines = [domaines]
    domaines = [d.lower().lstrip("@") for d in domaines]
    if not domaines:  # par défaut : personne ne peut s'inscrire seul
        return False
    return email.split("@")[-1].lower() in domaines


def _connexion(email: str, mdp: str):
    try:
        res = _client().auth.sign_in_with_password({"email": email, "password": mdp})
    except Exception as e:
        msg = str(e).lower()
        if "not confirmed" in msg:
            st.error("Adresse mail non confirmée : clique sur le lien reçu par mail.")
        else:
            st.error("Adresse mail ou mot de passe incorrect.")
        return
    if res and res.user:
        st.session_state["utilisateur"] = res.user.email
        st.rerun()
    st.error("Adresse mail ou mot de passe incorrect.")


def _inscription(email: str, mdp: str, mdp2: str):
    if not EMAIL_RE.match(email):
        st.error("Adresse mail invalide.")
    elif not _domaine_autorise(email):
        st.error("Cette adresse n'est pas autorisée à créer un compte. Utilise ton adresse professionnelle MH2O.")
    elif len(mdp) < MDP_MIN:
        st.error(f"Le mot de passe doit faire au moins {MDP_MIN} caractères.")
    elif mdp != mdp2:
        st.error("Les deux mots de passe ne sont pas identiques.")
    else:
        try:
            _client().auth.sign_up({"email": email, "password": mdp})
        except Exception:
            st.error("Création impossible (compte déjà existant ou service indisponible).")
            return
        st.success("Compte créé. Clique sur le lien de confirmation reçu par mail, puis connecte-toi.")


def exiger_connexion() -> str:
    """Affiche la page de connexion / création de compte et stoppe l'appli tant que
    l'utilisateur n'est pas connecté. Renvoie son adresse mail."""
    if st.session_state.get("utilisateur"):
        with st.sidebar:
            st.caption(f"👤 {st.session_state['utilisateur']}")
            if st.button("Se déconnecter"):
                st.session_state.pop("utilisateur", None)
                st.rerun()
        return st.session_state["utilisateur"]

    st.markdown("## 🏗️ Assistant CR MH2O")
    onglet_co, onglet_new = st.tabs(["Connexion", "Créer un compte"])
    with onglet_co:
        with st.form("connexion"):
            email = st.text_input("Adresse mail", placeholder="prenom.nom@mh2o-group.com")
            mdp = st.text_input("Mot de passe", type="password")
            if st.form_submit_button("Se connecter"):
                _connexion(email.strip().lower(), mdp)
    with onglet_new:
        with st.form("inscription"):
            email = st.text_input("Adresse mail professionnelle", placeholder="prenom.nom@mh2o-group.com")
            mdp = st.text_input(f"Mot de passe ({MDP_MIN} caractères minimum)", type="password")
            mdp2 = st.text_input("Confirme le mot de passe", type="password")
            if st.form_submit_button("Créer mon compte"):
                _inscription(email.strip().lower(), mdp, mdp2)
    st.stop()
