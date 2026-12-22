"""Connexion et création de compte (adresse mail + mot de passe) via Supabase Auth.

Secrets Streamlit nécessaires :

SUPABASE_URL = "https://xxxx.supabase.co"
SUPABASE_KEY = "clé « anon / public » du projet Supabase"
ALLOWED_EMAIL_DOMAINS = ["mh2o-group.com"]   # seules ces adresses peuvent créer un compte

Supabase stocke les mots de passe de façon chiffrée et envoie le mail de confirmation.
"""
import base64
import os
import re
from pathlib import Path

import streamlit as st

MDP_MIN = 6
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


BLEU_MH2O = "#0000FF"   # bleu MH2O
MARINE = "#06264A"


def _fond_css() -> str:
    """Photo `assets/fond.jpg` si elle existe, sinon l'illustration de chantier."""
    dossier = Path(__file__).parent / "assets"
    for nom, mime in (("fond.jpg", "image/jpeg"), ("fond.png", "image/png"), ("fond_chantier.svg", "image/svg+xml")):
        f = dossier / nom
        if f.exists():
            b64 = base64.b64encode(f.read_bytes()).decode()
            return f"url(data:{mime};base64,{b64})"
    return "none"


def _style_page_garde():
    st.markdown(
        f"""
<style>
[data-testid="stHeader"], [data-testid="stSidebar"], footer {{ display: none; }}
.stApp {{
  background: linear-gradient(100deg, rgba(0,8,70,.86) 0%, rgba(0,20,140,.55) 55%, rgba(0,8,70,.60) 100%),
              {_fond_css()} center / cover no-repeat fixed;
}}
.block-container {{ max-width: 1150px; padding-top: 9vh; }}
.pg-titre {{ color: #fff; font-size: 4rem; font-weight: 800; line-height: 1.05; margin: 0 0 1rem; }}
.pg-titre span {{ color: #8fb0ff; }}
.pg-texte {{ color: #e3efff; font-size: 1.05rem; max-width: 30rem; line-height: 1.5; }}
.pg-logo {{ color: #fff; font-weight: 700; letter-spacing: .25em; font-size: .95rem; margin-bottom: 2.2rem; }}
.pg-logo b {{ background: {BLEU_MH2O}; padding: .25rem .6rem; border-radius: 6px; letter-spacing: .15em; }}
/* carte de connexion (colonne de droite) */
[data-testid="stColumn"]:last-child > div {{
  background: rgba(0,8,70,.78); backdrop-filter: blur(6px);
  border: 1px solid rgba(255,255,255,.18); border-radius: 16px; padding: 1.6rem 1.6rem .8rem;
}}
[data-testid="stColumn"]:last-child label p, [data-testid="stColumn"]:last-child [data-testid="stTab"], [data-testid="stColumn"]:last-child [data-testid="stTab"] * {{ color: #fff !important; }}
[data-testid="stColumn"]:last-child [data-testid="stTab"][aria-selected="false"] {{ opacity: .7; }}
[data-testid="stColumn"]:last-child [data-testid="stTab"][aria-selected="true"] {{ font-weight: 700; }}
[data-testid="stColumn"]:last-child .react-aria-SelectionIndicator, [data-testid="stColumn"]:last-child [data-baseweb="tab-highlight"] {{ background: #8fb0ff !important; }}
[data-testid="stColumn"]:last-child [data-baseweb="input"] {{ background: #fff; border-radius: 6px; }}
[data-testid="stColumn"]:last-child input {{ color: #12263f !important; background: #fff !important; }}
[data-testid="stColumn"]:last-child [data-testid="stForm"] {{ border: none; padding: 0; }}
[data-testid="stColumn"]:last-child [data-testid="stFormSubmitButton"] button {{
  background: {BLEU_MH2O}; color: #fff; border: none; border-radius: 6px; padding: .5rem 1.6rem; font-weight: 600;
}}
[data-testid="stColumn"]:last-child [data-testid="stFormSubmitButton"] button:hover {{ background: #2a2aff; color: #fff; }}
@media (max-width: 800px) {{ .pg-titre {{ font-size: 2.6rem; }} }}
</style>
""",
        unsafe_allow_html=True,
    )


def _secret(nom, defaut=None):
    """Secret Streamlit, sinon variable d'environnement (Render, Docker…)."""
    try:
        valeur = st.secrets.get(nom)
    except Exception:
        valeur = None
    if valeur is None:
        valeur = os.environ.get(nom)
        if valeur is not None and nom == "ALLOWED_EMAIL_DOMAINS":
            valeur = [d.strip() for d in valeur.split(",") if d.strip()]  # « a.com, b.fr »
    return defaut if valeur is None else valeur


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
        client = _client()
        res = client.auth.sign_in_with_password({"email": email, "password": mdp})
    except Exception as e:
        msg = str(e).lower()
        if "not confirmed" in msg:
            st.error("Adresse mail non confirmée : clique sur le lien reçu par mail.")
        else:
            st.error("Adresse mail ou mot de passe incorrect.")
        return
    if res and res.user:
        st.session_state.pop("_deco", None)
        st.session_state.pop("_cookie_efface", None)
        st.session_state["utilisateur"] = res.user.email
        st.session_state["sb"] = client  # client connecté : sert aux requêtes protégées par utilisateur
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


COOKIE = "cr_session"
COOKIE_JOURS = 30


def _lire_cookie():
    try:
        return st.context.cookies.get(COOKIE)
    except Exception:
        return None


def _js_cookie(valeur: str, secondes: int):
    """Écrit (ou efface avec secondes=0) le cookie de session dans le navigateur."""
    import json

    import streamlit.components.v1 as components

    components.html(
        "<script>try{const p=window.parent;"
        f"p.document.cookie={json.dumps(COOKIE)}+'='+encodeURIComponent({json.dumps(valeur)})"
        f"+'; path=/; max-age={secondes}; SameSite=Lax'+(p.location.protocol==='https:'?'; Secure':'');"
        "}catch(e){}</script>",
        height=0,
    )


def _restaurer_session() -> bool:
    """Après un rechargement ou une coupure du navigateur, reconnecte via le cookie."""
    jeton = _lire_cookie()
    if not jeton or st.session_state.get("_deco"):
        return False
    try:
        client = _client()
        res = client.auth.refresh_session(jeton)
    except Exception:
        return False
    if res and res.user and res.session:
        st.session_state["utilisateur"] = res.user.email
        st.session_state["sb"] = client
        return True
    return False


def _synchroniser_cookie():
    """Garde le cookie à jour (le jeton de rafraîchissement change à chaque renouvellement)."""
    try:
        session = st.session_state["sb"].auth.get_session()
        jeton = session.refresh_token if session else None
    except Exception:
        return
    if jeton and jeton != _lire_cookie() and st.session_state.get("_cookie_ecrit") != jeton:
        _js_cookie(jeton, COOKIE_JOURS * 86400)
        st.session_state["_cookie_ecrit"] = jeton


def deconnexion():
    """Déconnecte et efface le cookie de session."""
    try:
        st.session_state["sb"].auth.sign_out()
    except Exception:
        pass
    st.session_state.clear()
    st.session_state["_deco"] = True


def exiger_connexion() -> str:
    """Affiche la page de connexion / création de compte et stoppe l'appli tant que
    l'utilisateur n'est pas connecté. Renvoie son adresse mail."""
    if st.session_state.get("utilisateur") and st.session_state.get("sb") is not None:
        _synchroniser_cookie()
        return st.session_state["utilisateur"]
    if _restaurer_session():
        _synchroniser_cookie()
        return st.session_state["utilisateur"]
    st.session_state.pop("utilisateur", None)
    if st.session_state.get("_deco") and not st.session_state.get("_cookie_efface"):
        _js_cookie("", 0)
        st.session_state["_cookie_efface"] = True

    _style_page_garde()
    gauche, droite = st.columns([1.15, 1], gap="large")
    with gauche:
        st.markdown(
            '<div class="pg-logo">OPC &amp; MAÎTRISE D\'ŒUVRE</div>'
            '<div class="pg-titre">Bienvenue<br>sur l\'<span>Assistant CR</span></div>'
            '<div class="pg-texte">Rédigez vos comptes rendus de chantier plus vite : '
            'notez vos observations, l\'assistant met en forme le CR. '
            'Connectez-vous avec votre adresse professionnelle MH2O.</div>',
            unsafe_allow_html=True,
        )
    with droite:
        _formulaires()
    st.stop()


def _formulaires():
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
