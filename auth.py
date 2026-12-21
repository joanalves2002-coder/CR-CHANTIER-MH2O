"""Connexion par adresse mail + mot de passe.

Les comptes sont déclarés dans les secrets Streamlit (jamais dans le code) :

[users]
"prenom.nom@mh2o.fr" = "pbkdf2$<sel>$<empreinte>"

Les mots de passe ne sont pas stockés en clair : on génère l'empreinte avec
`python make_hash.py` (voir le README).
"""
import hashlib
import hmac
import time

import streamlit as st

ITERATIONS = 200_000
MAX_ESSAIS = 5
PAUSE_SECONDES = 60


def hacher(mot_de_passe: str, sel: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", mot_de_passe.encode(), bytes.fromhex(sel), ITERATIONS
    ).hex()


def creer_empreinte(mot_de_passe: str, sel: str | None = None) -> str:
    import secrets

    sel = sel or secrets.token_hex(16)
    return f"pbkdf2${sel}${hacher(mot_de_passe, sel)}"


def _comptes() -> dict:
    try:
        return {k.strip().lower(): v for k, v in dict(st.secrets.get("users", {})).items()}
    except Exception:
        return {}


def _verifier(email: str, mot_de_passe: str) -> bool:
    empreinte = _comptes().get(email.strip().lower())
    if not empreinte:
        # même durée de calcul si le compte n'existe pas
        hacher(mot_de_passe, "00" * 16)
        return False
    try:
        _, sel, attendu = empreinte.split("$")
    except ValueError:
        return False
    return hmac.compare_digest(hacher(mot_de_passe, sel), attendu)


def exiger_connexion() -> str:
    """Affiche l'écran de connexion et stoppe l'appli tant que l'utilisateur n'est pas connecté.
    Renvoie l'adresse mail de l'utilisateur connecté."""
    if st.session_state.get("utilisateur"):
        with st.sidebar:
            st.caption(f"👤 {st.session_state['utilisateur']}")
            if st.button("Se déconnecter"):
                st.session_state.pop("utilisateur", None)
                st.rerun()
        return st.session_state["utilisateur"]

    st.markdown("## 🏗️ Assistant CR MH2O")
    st.caption("Connexion requise")

    if not _comptes():
        st.error("Aucun compte n'est configuré. Ajoute une section [users] dans les secrets de l'appli.")
        st.stop()

    bloque_jusqua = st.session_state.get("bloque_jusqua", 0)
    if time.time() < bloque_jusqua:
        st.error(f"Trop d'essais. Réessaie dans {int(bloque_jusqua - time.time())} s.")
        st.stop()

    with st.form("connexion"):
        email = st.text_input("Adresse mail", placeholder="prenom.nom@mh2o.fr")
        mdp = st.text_input("Mot de passe", type="password")
        ok = st.form_submit_button("Se connecter")

    if ok:
        if _verifier(email, mdp):
            st.session_state["utilisateur"] = email.strip().lower()
            st.session_state["essais"] = 0
            st.rerun()
        else:
            st.session_state["essais"] = st.session_state.get("essais", 0) + 1
            if st.session_state["essais"] >= MAX_ESSAIS:
                st.session_state["bloque_jusqua"] = time.time() + PAUSE_SECONDES
                st.session_state["essais"] = 0
            st.error("Adresse mail ou mot de passe incorrect.")
    st.stop()
