"""Chantiers : chaque utilisateur crée ses chantiers, et chaque chantier garde ses propres CR.

Les données sont dans Supabase (tables `cr_chantiers` et `cr_comptes_rendus`, voir `supabase_chantiers.sql`).
Chaque ligne est protégée par une règle (RLS) : un utilisateur ne voit que ses propres chantiers.
"""
import base64
import html
from datetime import date

import streamlit as st

# Clés de session à vider quand on change de chantier : les CR ne doivent jamais se mélanger
_CLES_CR = ("points", "points_liste", "_points_source", "mises_a_jour", "ouverts", "sections",
            "doc_bytes", "num_cr", "date_cr", "prochain", "points_edites", "maj_editees", "cr_genere")


def _db():
    sb = st.session_state.get("sb")
    if sb is None:
        st.error("Session expirée : reconnecte-toi.")
        st.stop()
    session = sb.auth.get_session()  # renouvelle le jeton si besoin
    if session:
        sb.postgrest.auth(session.access_token)
    return sb


def _erreur_base(e: Exception):
    st.error(
        "La base des chantiers n'est pas disponible. Si c'est la première utilisation, "
        "les tables n'ont pas encore été créées dans Supabase.\n\n" + str(e)[:300]
    )
    st.stop()


def lister() -> list[dict]:
    try:
        sb = _db()
        chantiers = sb.table("cr_chantiers").select("id,nom,client,adresse,created_at").order("created_at", desc=True).execute().data
        crs = sb.table("cr_comptes_rendus").select("chantier_id,numero,date_cr").execute().data
    except Exception as e:  # noqa: BLE001
        _erreur_base(e)
    dernier = {}
    for c in crs:
        n = c.get("numero") or 0
        if c["chantier_id"] not in dernier or n >= (dernier[c["chantier_id"]].get("numero") or 0):
            dernier[c["chantier_id"]] = c
    for ch in chantiers:
        ch["dernier"] = dernier.get(ch["id"])
    return chantiers


def creer(nom: str, client: str = "", adresse: str = "") -> dict:
    res = _db().table("cr_chantiers").insert({"nom": nom.strip(), "client": client.strip(), "adresse": adresse.strip()}).execute()
    return res.data[0]


def supprimer(chantier_id: str):
    _db().table("cr_chantiers").delete().eq("id", chantier_id).execute()


def dernier_cr(chantier_id: str):
    """Dernier CR enregistré du chantier : {numero, date_cr, nom_fichier, octets} ou None (mis en cache en session)."""
    cle = f"dernier_{chantier_id}"
    if cle not in st.session_state:
        rows = (_db().table("cr_comptes_rendus").select("numero,date_cr,nom_fichier,fichier")
                .eq("chantier_id", chantier_id).order("numero", desc=True).order("created_at", desc=True)
                .limit(1).execute().data)
        r = rows[0] if rows else None
        st.session_state[cle] = (
            {"numero": r["numero"], "date_cr": r["date_cr"], "nom_fichier": r["nom_fichier"],
             "octets": base64.b64decode(r["fichier"])} if r else None
        )
    return st.session_state[cle]


def enregistrer_cr(chantier_id: str, numero, jour: date, nom_fichier: str, octets: bytes):
    """Enregistre le CR généré comme nouveau « dernier CR » du chantier (remplace le même numéro)."""
    sb = _db()
    try:
        numero = int(numero)
    except (TypeError, ValueError):
        numero = None
    if numero is not None:
        sb.table("cr_comptes_rendus").delete().eq("chantier_id", chantier_id).eq("numero", numero).execute()
    sb.table("cr_comptes_rendus").insert({
        "chantier_id": chantier_id, "numero": numero, "date_cr": jour.isoformat(),
        "nom_fichier": nom_fichier, "fichier": base64.b64encode(octets).decode(),
    }).execute()
    st.session_state[f"dernier_{chantier_id}"] = {
        "numero": numero, "date_cr": jour.isoformat(), "nom_fichier": nom_fichier, "octets": octets}


def _ouvrir(chantier_id):
    if st.session_state.get("chantier_id") != chantier_id:
        for k in list(st.session_state):
            if k in _CLES_CR or k.startswith(("pt_", "dernier_", "autre_")):
                st.session_state.pop(k, None)
    st.session_state["chantier_id"] = chantier_id
    st.session_state["creation"] = False


def _formulaire_creation(premier: bool = False):
    with st.container(border=True):
        st.markdown("#### Nouveau chantier" if not premier else "#### Crée ton premier chantier")
        st.caption("Chaque chantier a son propre historique de CR : ils ne se mélangent jamais.")
        with st.form("nouveau_chantier", clear_on_submit=True):
            nom = st.text_input("Nom du chantier *", placeholder="Ex : Résidence Delphine – Montévrain")
            c1, c2 = st.columns(2)
            client = c1.text_input("Maître d'ouvrage / client", placeholder="Ex : Nexity")
            adresse = c2.text_input("Adresse", placeholder="Ex : 12 rue des Lilas, 77144 Montévrain")
            if st.form_submit_button("Créer le chantier", type="primary"):
                if not nom.strip():
                    st.error("Donne un nom au chantier.")
                else:
                    ch = creer(nom, client, adresse)
                    _ouvrir(ch["id"])
                    st.rerun()


def _date_fr(iso):
    try:
        return date.fromisoformat(iso).strftime("%d/%m/%Y")
    except Exception:  # noqa: BLE001
        return "—"


def interface() -> dict:
    """Barre latérale + écran d'accueil. Renvoie le chantier ouvert, ou arrête l'appli s'il n'y en a pas."""
    liste = lister()
    ids = [c["id"] for c in liste]
    if st.session_state.get("chantier_id") not in ids:
        st.session_state["chantier_id"] = None
    courant = st.session_state.get("chantier_id")

    with st.sidebar:
        st.markdown('<div class="marque">Assistant CR</div>', unsafe_allow_html=True)
        st.markdown('<div class="titre-side">MES CHANTIERS</div>', unsafe_allow_html=True)
        for c in liste:
            if st.button(c["nom"], key=f"side_{c['id']}", width="stretch",
                         type="primary" if c["id"] == courant else "secondary"):
                _ouvrir(c["id"])
                st.rerun()
        if st.button("+ Nouveau chantier", key="side_new", width="stretch"):
            st.session_state["creation"] = True
            st.session_state["chantier_id"] = None
            st.rerun()
        st.markdown('<div class="espace"></div>', unsafe_allow_html=True)
        st.markdown(f'<div class="mail">{html.escape(st.session_state.get("utilisateur", ""))}</div>', unsafe_allow_html=True)
        if st.button("Se déconnecter", key="logout", width="stretch"):
            import auth

            auth.deconnexion()
            st.rerun()

    if courant:
        return next(c for c in liste if c["id"] == courant)

    # Écran d'accueil : cartes des chantiers + création
    st.markdown('<div class="entete"><h1>Mes chantiers</h1>'
                '<p>Choisis un chantier pour rédiger son prochain CR, ou crées-en un nouveau.</p></div>',
                unsafe_allow_html=True)
    if not liste or st.session_state.get("creation"):
        _formulaire_creation(premier=not liste)
    if liste:
        cols = st.columns(3)
        for i, c in enumerate(liste):
            with cols[i % 3].container(border=True):
                st.markdown(f"**{c['nom']}**")
                st.caption(" · ".join(x for x in (c.get("client"), c.get("adresse")) if x) or "—")
                d = c.get("dernier")
                st.markdown(
                    f"<span class='pastille'>CR n°{d['numero']} · {_date_fr(d['date_cr'])}</span>" if d and d.get("numero") is not None
                    else "<span class='pastille vide'>Aucun CR enregistré</span>", unsafe_allow_html=True)
                if st.button("Ouvrir", key=f"open_{c['id']}", width="stretch"):
                    _ouvrir(c["id"])
                    st.rerun()
    st.stop()


def supprimer_chantier_ui(chantier: dict):
    """Petite zone « danger » en bas de page du chantier."""
    with st.expander("Supprimer ce chantier"):
        st.warning("Supprime le chantier et tous ses CR enregistrés. Irréversible.")
        if st.checkbox("Oui, je veux le supprimer", key=f"conf_del_{chantier['id']}"):
            if st.button("Supprimer définitivement", key=f"del_{chantier['id']}"):
                supprimer(chantier["id"])
                st.session_state["chantier_id"] = None
                st.rerun()
