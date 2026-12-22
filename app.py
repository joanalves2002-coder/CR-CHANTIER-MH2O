import streamlit as st
import anthropic
import re
import json
from docx import Document
from docx.shared import RGBColor
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx.table import _Cell, _Row
from copy import deepcopy
import io
import hashlib
import os
from datetime import date, timedelta

# ── Config page ──────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="Assistant CR — MH2O",
    page_icon="🏗️",
    layout="wide"
)

# ── Connexion (adresse mail + mot de passe) ───────────────────────────────────
from auth import exiger_connexion
exiger_connexion()

# ── Style ─────────────────────────────────────────────────────────────────────
import html
import chantiers

BLEU_MH2O = "#0000FF"
st.markdown(f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');
html, body, .stApp, [data-testid="stSidebar"] {{ font-family: 'Inter', sans-serif; }}
.stApp {{ background: #f3f5fa; }}
#MainMenu, footer {{ visibility: hidden; }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ max-width: 1080px; padding-top: 2.2rem; padding-bottom: 5rem; }}

/* barre latérale */
[data-testid="stSidebar"] {{ background: #081231; }}
[data-testid="stSidebar"] * {{ color: #e6ecfb; }}
[data-testid="stSidebar"] .marque {{ font-weight: 800; font-size: 1.35rem; color: #fff; padding: .4rem 0 1.2rem; letter-spacing: -.01em; }}
[data-testid="stSidebar"] .titre-side {{ font-size: .7rem; letter-spacing: .14em; color: #7f93c4; margin: .4rem 0 .5rem; font-weight: 600; }}
[data-testid="stSidebar"] .espace {{ height: 1.5rem; }}
[data-testid="stSidebar"] .stButton button {{
  background: rgba(255,255,255,.05); border: 1px solid rgba(255,255,255,.12); border-radius: 10px;
  justify-content: flex-start; text-align: left; font-weight: 500; padding: .55rem .8rem; }}
[data-testid="stSidebar"] .stButton button:hover {{ background: rgba(255,255,255,.12); border-color: rgba(255,255,255,.3); }}
[data-testid="stSidebar"] .stButton button[kind="primary"] {{ background: {BLEU_MH2O}; border-color: {BLEU_MH2O}; font-weight: 700; }}
[data-testid="stSidebar"] .mail {{ color: #7f93c4; font-size: .82rem; margin: 0 0 .6rem; word-break: break-all; }}

/* en-tête */
.entete {{ background: linear-gradient(120deg, #081231 0%, #0a2a8f 60%, {BLEU_MH2O} 140%);
  color: #fff; padding: 1.7rem 2rem; border-radius: 18px; margin-bottom: 1.6rem;
  box-shadow: 0 10px 30px rgba(8,18,49,.18); }}
.entete .sur {{ font-size: .7rem; letter-spacing: .16em; color: #9db4f5; font-weight: 600; }}
.entete h1 {{ color: #fff; margin: .2rem 0 .3rem; font-size: 1.9rem; font-weight: 800; letter-spacing: -.02em; padding: 0; }}
.entete p {{ color: #c8d6fa; margin: 0; font-size: .95rem; }}
.pastille {{ display: inline-block; background: #e8edff; color: #0a2a8f; border-radius: 999px; padding: .18rem .7rem; font-size: .78rem; font-weight: 600; margin-bottom: .6rem; }}
.pastille.vide {{ background: #eef0f5; color: #6b7690; }}
.entete .pastille {{ background: rgba(255,255,255,.16); color: #fff; margin: .8rem .4rem 0 0; }}

/* étapes */
.etape {{ display: flex; align-items: center; gap: .8rem; margin: 2.2rem 0 .9rem; }}
.etape .num {{ width: 2rem; height: 2rem; border-radius: 50%; background: {BLEU_MH2O}; color: #fff; font-weight: 700;
  display: flex; align-items: center; justify-content: center; font-size: .95rem; flex: none; }}
.etape h3 {{ margin: 0; padding: 0; font-size: 1.25rem; font-weight: 700; color: #0b1530; letter-spacing: -.01em; }}

/* cartes et champs */
[data-testid="stVerticalBlockBorderWrapper"] {{ background: #fff; border-radius: 14px; border-color: #e3e8f3; box-shadow: 0 2px 10px rgba(8,18,49,.04); }}
[data-testid="stExpander"] {{ background: #fff; border-radius: 12px; border-color: #e3e8f3; }}
.stTextInput input, .stTextArea textarea, .stDateInput input, [data-baseweb="select"] > div {{ border-radius: 10px; }}
[data-testid="stFileUploaderDropzone"] {{ background: #fff; border: 2px dashed #b9c6ea; border-radius: 14px; }}
.stButton button[kind="primary"], .stDownloadButton button, [data-testid="stFormSubmitButton"] button {{
  background: {BLEU_MH2O}; color: #fff; border: none; border-radius: 10px; font-weight: 600; padding: .6rem 1.2rem; }}
.stButton button[kind="primary"]:hover, .stDownloadButton button:hover, [data-testid="stFormSubmitButton"] button:hover {{ background: #2a2aff; color: #fff; }}
.stButton button[kind="secondary"] {{ border-radius: 10px; }}
.bandeau-cr {{ background: #fff; border: 1px solid #e3e8f3; border-radius: 14px; padding: 1rem 1.3rem; }}
.bandeau-cr b {{ color: #0b1530; }}
</style>
""", unsafe_allow_html=True)

# ── Chantier : choix dans la barre latérale (s'arrête ici tant qu'aucun n'est ouvert) ──
chantier = chantiers.interface()
CID = chantier["id"]

_infos = " · ".join(x for x in (chantier.get("client"), chantier.get("adresse")) if x)
_dernier = chantier.get("dernier")
_pastille = (f"<span class='pastille'>Dernier CR : n°{_dernier['numero']}</span>"
             if _dernier and _dernier.get("numero") is not None else "<span class='pastille'>Premier CR</span>")
st.markdown(
    f"<div class='entete'><div class='sur'>CHANTIER</div><h1>{html.escape(chantier['nom'])}</h1>"
    f"<p>{html.escape(_infos) or 'Rédige le prochain compte rendu de ce chantier'}</p>{_pastille}</div>",
    unsafe_allow_html=True,
)


def etape(n, titre):
    st.markdown(f"<div class='etape'><div class='num'>{n}</div><h3>{titre}</h3></div>", unsafe_allow_html=True)


# Clé lue dans .streamlit/secrets.toml ou la variable d'environnement, sinon saisie manuelle
try:
    cle_defaut = st.secrets.get("ANTHROPIC_API_KEY", "")
except Exception:
    cle_defaut = ""
cle_defaut = cle_defaut or os.environ.get("ANTHROPIC_API_KEY", "")
if cle_defaut:
    api_key = cle_defaut  # jamais renvoyée au navigateur
else:
    with st.sidebar:
        api_key = st.text_input("Clé API Claude", type="password", placeholder="sk-ant-...")

# ── Constantes ────────────────────────────────────────────────────────────────
BLEU = RGBColor(0x00, 0x00, 0xFF)
BLEU_TITRE = RGBColor(0x98, 0xB5, 0xD8)
NOIR = RGBColor(0x00, 0x00, 0x00)
ROUGE = RGBColor(0xFF, 0x00, 0x00)

# ── Fonctions ─────────────────────────────────────────────────────────────────

def ecrire_dans_cellule(cell, texte, gras_majuscules=False, couleur=BLEU, ajouter=False):
    """Écrit en bleu (par défaut) en reprenant la police de la cellule ; entreprises (MAJUSCULES) en gras si demandé.
    ajouter=True ajoute le texte à la ligne, sous le texte existant, au lieu de le remplacer."""
    paras = cell.paragraphs
    if ajouter:
        para = next((p for p in reversed(paras) if p.text.strip()), paras[-1])
        runs_texte = [r for r in para.runs if r.text.strip()]
        run_modele = runs_texte[-1] if runs_texte else None
        # Le complément va à la ligne : nouveau paragraphe sous le dernier, même mise en forme
        nouveau = deepcopy(para._p)
        for enfant in list(nouveau):
            if enfant.tag != qn("w:pPr"):
                nouveau.remove(enfant)
        para._p.addnext(nouveau)
        para = Paragraph(nouveau, para._parent)
    else:
        for para in paras[1:]:
            para._p.getparent().remove(para._p)
        para = paras[0]
        # Mise en forme du premier run existant (police, taille…) à réutiliser
        run_modele = next((r for r in para.runs if r.text.strip()), None)
    rpr = run_modele._r.rPr if run_modele is not None else None
    if rpr is None and para._p.pPr is not None:
        # Cellule vide : Word garde la mise en forme sur la marque de paragraphe
        rpr = para._p.pPr.find(qn("w:rPr"))
    rpr = deepcopy(rpr) if rpr is not None else None
    if not ajouter:
        for enfant in list(para._p):
            if enfant.tag != qn("w:pPr"):
                para._p.remove(enfant)
    tokens = re.split(r'(\b[A-Z]{2}[A-Z0-9\-&/]*\b)', texte) if gras_majuscules else [texte]
    for token in tokens:
        if not token:
            continue
        run = para.add_run(token)
        if rpr is not None:
            run._r.insert(0, deepcopy(rpr))
        run.font.color.rgb = couleur
        if gras_majuscules:
            run.bold = bool(re.match(r'^[A-Z]{2}[A-Z0-9\-&/]*$', token))


def ligne_modele(table):
    """Dernière ligne remplie du tableau, ou None."""
    return next((r for r in reversed(table.rows[1:]) if r.cells[0].text.strip()), None)


def ajouter_ligne(table, modele):
    """Nouvelle ligne copiée sur le modèle : mêmes largeurs, bordures et alignements."""
    if modele is None:
        row = table.add_row()
    else:
        tr = deepcopy(modele._tr)
        table.rows[-1]._tr.addnext(tr)
        row = _Row(tr, table)
    # Cellules réelles (une cellule fusionnée n'apparaît qu'une fois)
    return [_Cell(tc, table) for tc in row._tr.tc_lst]


def colonnes_du_tableau(table, nb_cellules):
    """Repère les colonnes d'après l'en-tête (ACTION PAR, NOTE LE, POUR LE, FAIT LE)."""
    roles = {"texte": 0}
    entetes = [_Cell(tc, table).text.upper() for tc in table.rows[0]._tr.tc_lst]
    if len(entetes) == nb_cellules:
        for i, nom in enumerate(entetes[1:], start=1):
            if "ACTION" in nom or "RESP" in nom:
                roles.setdefault("responsable", i)
            elif "NOTE" in nom:
                roles.setdefault("note_le", i)
            elif "POUR" in nom or "CHÉANCE" in nom or "CHEANCE" in nom:
                roles.setdefault("pour_le", i)
            elif "FAIT" in nom:
                roles.setdefault("fait_le", i)
    if len(roles) == 1:
        # En-tête non reconnu : ordre habituel
        for i, role in enumerate(["responsable", "note_le", "pour_le", "fait_le"], start=1):
            if i < nb_cellules:
                roles[role] = i
    return roles


JOURS_FR = ["LUNDI", "MARDI", "MERCREDI", "JEUDI", "VENDREDI", "SAMEDI", "DIMANCHE"]
MOIS_FR = ["JANVIER", "FÉVRIER", "MARS", "AVRIL", "MAI", "JUIN",
           "JUILLET", "AOÛT", "SEPTEMBRE", "OCTOBRE", "NOVEMBRE", "DÉCEMBRE"]

# Mots en majuscules qui ne sont pas des entreprises
MOTS_EXCLUS = {
    "PA", "PM", "EN", "ATT", "ATTENTE", "FAIT", "CR", "RDV", "BAT", "NB", "OK", "NON", "ACTION PAR",
    "DESIGNATION", "REUNION", "RÉUNION", "DATE", "STATUT", "OBS", "RESP", "LE", "LA",
    "LES", "DE", "DU", "DES", "ET", "AU", "AUX", "SUR", "POUR", "PAR",
} | set(JOURS_FR) | set(MOIS_FR)


def tous_les_paragraphes(doc):
    """Tous les paragraphes : corps, tableaux, zones de texte, en-têtes et pieds de page."""
    racines = [doc.element.body]
    for sec in doc.sections:
        for hf in (sec.header, sec.first_page_header, sec.even_page_header,
                   sec.footer, sec.first_page_footer, sec.even_page_footer):
            # Un en-tête lié au précédent n'a pas de contenu propre
            if not hf.is_linked_to_previous:
                racines.append(hf._element)
    paragraphes, vus = [], set()
    for racine in racines:
        if id(racine) in vus:
            continue
        vus.add(id(racine))
        paragraphes.extend(Paragraph(p, None) for p in racine.iter(qn("w:p")))
    return paragraphes


def remplacer_texte_paragraphe(para, nouveau):
    """Remplace le texte d'un paragraphe découpé en plusieurs runs, en gardant la mise en forme du 1er."""
    runs = [r for r in para.runs if r.text]
    if not runs:
        return
    runs[0].text = nouveau
    for run in runs[1:]:
        run.text = ""


def infos_cr_precedent(doc):
    """Extrait (numéro, heure du RDV) du CR précédent, None si introuvable."""
    numero, heure = None, None
    for para in tous_les_paragraphes(doc):
        txt = para.text.upper()
        if numero is None and ("CR DE REUNION" in txt or "CR DE RÉUNION" in txt):
            m = re.search(r'N°\s*(\d+)', txt)
            if m:
                numero = int(m.group(1))
        if heure is None and "PROCHAIN RDV" in txt:
            m = re.search(r'(\d{1,2})\s*[H:]\s*(\d{2})?', txt)
            if m:
                heure = f"{int(m.group(1)):02d}h{m.group(2) or '00'}"
    return numero, heure


def remplacer_couverture(doc, octets, recadrer=True):
    """Remplace la photo de couverture (première image du corps) par celle déposée.
    La photo est convertie en JPEG léger ; le cadre d'origine est conservé (recadrage ou photo entière)."""
    from PIL import Image, ImageOps
    A = "http://schemas.openxmlformats.org/drawingml/2006/main"
    WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
    blip = next(iter(doc.element.body.iter(f"{{{A}}}blip")), None)
    if blip is None:
        return False
    rid = blip.get(qn("r:embed"))
    part = doc.part.related_parts[rid]
    inline = blip.xpath("ancestor::wp:inline")[0]
    cadre_w, cadre_h = (int(x) for x in (inline.find(f"{{{WP}}}extent").get("cx"), inline.find(f"{{{WP}}}extent").get("cy")))

    img = ImageOps.exif_transpose(Image.open(io.BytesIO(octets))).convert("RGB")
    if recadrer:
        px_w = 2000  # largeur en pixels, hauteur au même rapport que le cadre
        img = ImageOps.fit(img, (px_w, round(px_w * cadre_h / cadre_w)), method=Image.LANCZOS)
        w_emu, h_emu = cadre_w, cadre_h
    else:
        k = min(cadre_w / img.width, cadre_h / img.height)
        w_emu, h_emu = int(img.width * k), int(img.height * k)
    img.thumbnail((2000, 2000))
    sortie = io.BytesIO()
    img.save(sortie, "JPEG", quality=85, optimize=True)
    part._blob = sortie.getvalue()
    # le fichier d'origine peut être un PNG : on garde la partie mais on passe son type en JPEG
    if not str(part.partname).lower().endswith((".jpg", ".jpeg")):
        from docx.opc.packuri import PackURI
        part.partname = PackURI(re.sub(r"\.\w+$", ".jpeg", str(part.partname)))
        part._content_type = "image/jpeg"

    inline.find(f"{{{WP}}}extent").set("cx", str(w_emu))
    inline.find(f"{{{WP}}}extent").set("cy", str(h_emu))
    for ext in inline.iter(f"{{{A}}}ext"):
        if ext.get("cx") and ext.get("cy"):
            ext.set("cx", str(w_emu)); ext.set("cy", str(h_emu))
    for sr in inline.iter(f"{{{A}}}srcRect"):
        for k_ in ("l", "t", "r", "b"):
            sr.attrib.pop(k_, None)
    return True


def formater_rdv(jour, heure):
    """Ex : MARDI 03 NOVEMBRE 2026 à 09h00"""
    return f"{JOURS_FR[jour.weekday()]} {jour.day:02d} {MOIS_FR[jour.month - 1]} {jour.year} à {heure}"


def entreprises_connues(doc, index_tables):
    """Noms courts utilisés dans la colonne ACTION PAR (ROC, 3G, MOA, MOEX…), du plus fréquent au moins fréquent."""
    valeurs = []
    for i in index_tables:
        table = doc.tables[i]
        for row in table.rows[1:]:
            tcs = row._tr.tc_lst
            roles = colonnes_du_tableau(table, len(tcs))
            if "responsable" in roles:
                texte = " ".join(_Cell(tcs[roles["responsable"]], table).text.split())
                # « ROC/ MOEX - MOA » → ROC, MOEX, MOA
                valeurs += [v.strip() for v in re.split(r'\s*[/,]\s*|\s+-\s+', texte) if v.strip()]
    simples = set(valeurs)
    noms = []
    for v in valeurs:
        mots = v.split()
        # « MOA MOEX » = deux noms déjà connus ; « ROC FACADE » reste un nom
        morceaux = mots if len(mots) > 1 and all(m in simples for m in mots) else [v]
        noms += [m for m in morceaux if m.upper() not in MOTS_EXCLUS and not m.isdigit()]
    return sorted(set(noms), key=lambda n: -noms.count(n))


def apercu_sections(doc, sections, nb=4):
    """Derniers points de chaque section, pour que l'IA voie de quoi parle chacune."""
    apercu = {}
    for nom, i in sections.items():
        textes = [" ".join(r.cells[0].text.split()) for r in doc.tables[i].rows[1:]]
        apercu[nom] = [t[:150] for t in textes if t][-nb:]
    return apercu


def intervenants_du_chantier(doc):
    """Tableau des intervenants (en-tête DESIGNATION) : [{"lot": ..., "entreprise": ...}].
    Entreprise vide = pas encore désignée."""
    lots = {}
    for table in doc.tables:
        if not table.rows or "DESIGNATION" not in table.rows[0].cells[0].text.upper():
            continue
        for row in table.rows[1:]:
            cells = row.cells
            if len(cells) < 2:
                continue
            lot = " ".join(cells[0].text.split())
            if lot and lot not in lots:
                # 1re ligne du lot = nom de l'entreprise (les suivantes : adresse, contacts)
                lots[lot] = " ".join(cells[1].text.split())
    return [{"lot": lot, "entreprise": ent} for lot, ent in lots.items()]


STATUTS_PRESENCE = ["Présent", "Représenté", "Excusé", "Absent"]


def _nombre(texte):
    return int(re.sub(r"\D", "", texte or "") or 0)


def personnes_presence(doc):
    """Personnes des tableaux de présence (colonnes D P E A N en bout de ligne).
    Chaque personne : lot / entreprise, nom, statut de la dernière réunion, nombre d'absences."""
    personnes = []
    for i, table in enumerate(doc.tables):
        entetes = [" ".join(_Cell(tc, table).text.split()).upper() for tc in table.rows[0]._tr.tc_lst]
        if not entetes or "DESIGNATION" not in entetes[0] or entetes[-5:] != ["D", "P", "E", "A", "N"]:
            continue
        lot = entreprise = ""
        for j in range(1, len(table.rows)):
            tcs = table.rows[j]._tr.tc_lst
            if len(tcs) < 6:
                continue
            cellules = [_Cell(tc, table) for tc in tcs]
            n_par = [p.text.strip() for p in cellules[-1].paragraphs]
            if not any(re.fullmatch(r"\d{1,2}", x) for x in n_par):
                # ligne de lot / entreprise / adresse
                if cellules[0].text.strip():
                    lot = " ".join(cellules[0].text.split())
                    entreprise = " ".join(cellules[1].text.split())
                elif not entreprise:
                    entreprise = " ".join(cellules[1].text.split())
                continue
            noms = [p.text.strip() for p in cellules[1].paragraphs if p.text.strip()]
            idx = [m for m, x in enumerate(n_par) if re.fullmatch(r"\d{1,2}", x)]  # une personne par compteur N
            for k, pi in enumerate(idx):
                def marque(cell):
                    ps = cell.paragraphs
                    return pi < len(ps) and "X" in ps[pi].text.upper()
                statut = "Présent" if marque(cellules[-4]) else "Excusé" if marque(cellules[-3]) else "Absent"
                personnes.append({
                    "table": i, "ligne": j, "k": k, "para": pi,
                    "lot": lot, "entreprise": entreprise,
                    "nom": noms[k] if k < len(noms) else "(contact sans nom)",
                    "statut": statut,
                    "absences": _nombre(n_par[pi]),
                })
    return personnes


def _poser(para, texte, couleur=BLEU):
    """Remplace le contenu d'un paragraphe en gardant la police (ou le vide si texte vaut "")."""
    modele = next((r for r in para.runs if r._r.rPr is not None), None)
    rpr = modele._r.rPr if modele is not None else (
        para._p.pPr.find(qn("w:rPr")) if para._p.pPr is not None else None)
    rpr = deepcopy(rpr) if rpr is not None else None
    for enfant in list(para._p):
        if enfant.tag != qn("w:pPr"):
            para._p.remove(enfant)
    if texte:
        run = para.add_run(texte)
        if rpr is not None:
            run._r.insert(0, deepcopy(rpr))
        run.font.color.rgb = couleur
    elif rpr is not None:
        # on garde la mise en forme sur la marque de paragraphe pour le prochain CR
        ppr = para._p.get_or_add_pPr()
        if ppr.find(qn("w:rPr")) is None:
            marque = deepcopy(rpr)
            for c in marque.findall(qn("w:color")):
                marque.remove(c)
            ppr.append(marque)


def appliquer_presence(doc, personnes, statuts):
    """Écrit un X en bleu dans P, E ou A selon le statut ; une absence ajoute 1 au N (cumul de CR en CR)."""
    nb = 0
    for pers, statut in zip(personnes, statuts):
        tcs = doc.tables[pers["table"]].rows[pers["ligne"]]._tr.tc_lst
        cell = {"P": _Cell(tcs[-4], doc.tables[pers["table"]]), "E": _Cell(tcs[-3], doc.tables[pers["table"]]),
                "A": _Cell(tcs[-2], doc.tables[pers["table"]]), "N": _Cell(tcs[-1], doc.tables[pers["table"]])}
        k = pers["para"]
        for c in cell.values():  # cellule avec moins de paragraphes que de personnes : on en ajoute
            while len(c.paragraphs) <= k:
                dernier = c.paragraphs[-1]._p
                copie = deepcopy(dernier)
                dernier.addnext(copie)
        # Représenté : coché en P (quelqu'un était là pour l'entreprise), compteur d'absences inchangé
        choix = {"Présent": "P", "Représenté": "P", "Excusé": "E", "Absent": "A"}.get(statut, "A")
        for lettre in ("P", "E", "A"):
            _poser(cell[lettre].paragraphs[k], "X" if lettre == choix else "")
        if choix == "A":
            _poser(cell["N"].paragraphs[k], f"{pers['absences'] + 1:02d}")
        nb += 1
    return nb



def repasser_en_noir(doc):
    """Les ajouts bleus du CR précédent deviennent de l'historique (noir)."""
    nb = 0
    for para in tous_les_paragraphes(doc):
        for run in para.runs:
            if run.font.color.type is not None and run.font.color.rgb == BLEU:
                run.font.color.rgb = NOIR
                nb += 1
    return nb


def lire_date(texte):
    """« 31-03-26 », « 31/03/2026 »… en début de texte → date, sinon None."""
    m = re.match(r'\s*(\d{1,2})[-/](\d{1,2})[-/](\d{4}|\d{2})\b', texte or "")
    if not m:
        return None
    jour, mois, annee = (int(x) for x in m.groups())
    try:
        return date(annee if annee > 99 else 2000 + annee, mois, jour)
    except ValueError:
        return None


def cellules_du_point(doc, pid):
    """« T12-L5 » → (tableau, cellules réelles de la ligne, rôles des colonnes)."""
    i, j = (int(x) for x in re.findall(r'\d+', pid))
    table = doc.tables[i]
    tcs = table.rows[j]._tr.tc_lst
    return table, tcs, colonnes_du_tableau(table, len(tcs))


def points_ouverts(doc, sections):
    """Actions du CR précédent pas encore soldées (FAIT LE vide, RAPPEL, EN ATT, EN COURS…).
    Les points PM (pour mémoire) ne sont pas suivis, sauf s'ils sont déjà en rappel."""
    ouverts = []
    for nom, i in sections.items():
        table = doc.tables[i]
        for j in range(1, len(table.rows)):
            pid = f"T{i}-L{j}"
            _, tcs, roles = cellules_du_point(doc, pid)
            if not {"texte", "pour_le", "fait_le"} <= roles.keys() or max(roles.values()) >= len(tcs):
                continue
            val = {r: " ".join(_Cell(tcs[idx], table).text.split()) for r, idx in roles.items()}
            fait, pour = val["fait_le"].upper(), val["pour_le"].upper()
            if not val["texte"] or fait == "FAIT LE":  # ligne vide ou en-tête répété
                continue
            if lire_date(fait) or fait in ("FAIT", "NON FAIT", "PM") or fait.startswith("SANS OBJET"):
                continue
            if pour == "PM" and not fait.startswith(("RAPPEL", "EN ")):
                continue
            ouverts.append({"id": pid, "section": nom, "texte": val["texte"],
                            "responsable": val.get("responsable", ""), "note_le": val.get("note_le", ""),
                            "pour_le": val["pour_le"], "fait_le": val["fait_le"]})
    return ouverts


def libelle_retard(point, n):
    """Texte à écrire dans FAIT LE : « RETARD DE 12 JOURS » si la case disait RETARD, sinon « RAPPEL 12 JOURS DE RETARD »."""
    jours = f"{n} JOUR" + ("S" if n > 1 else "")
    if point["fait_le"].upper().startswith("RETARD"):
        return f"RETARD DE {jours}"
    return f"RAPPEL {jours} DE RETARD"


def retard_jours(point, jour):
    """Jours de retard à la date du CR si l'échéance est dépassée et le point sans suite (vide ou RAPPEL)."""
    fait = point["fait_le"].upper()
    if fait and not fait.startswith(("RAPPEL", "RETARD")):
        return None
    debut = lire_date(point["pour_le"])
    if debut is None and point["pour_le"].upper() == "SANS DELAI" and "JOURS" in fait:
        debut = lire_date(point["note_le"])  # « SANS DELAI » : retard compté depuis la note
    if debut is None or debut >= jour:
        return None
    return (jour - debut).days


def maj_cellule(doc, pid, role, texte, couleur=BLEU, ajouter=False):
    """Écrit dans une colonne d'une ligne existante du CR."""
    table, tcs, roles = cellules_du_point(doc, pid)
    if role in roles and roles[role] < len(tcs):
        ecrire_dans_cellule(_Cell(tcs[roles[role]], table), texte,
                            gras_majuscules=(role == "texte"), couleur=couleur, ajouter=ajouter)


# ── Upload ────────────────────────────────────────────────────────────────────
etape(1, "CR précédent")
dernier = chantiers.dernier_cr(CID)
doc_bytes = None
if dernier and not st.session_state.get(f"autre_{CID}"):
    with st.container(border=True):
        c_info, c_btn = st.columns([4, 2], vertical_alignment="center")
        c_info.markdown(
            f"**CR n°{dernier['numero'] if dernier['numero'] is not None else '?'}** du {chantiers._date_fr(dernier['date_cr'])} "
            f"· repris automatiquement pour ce chantier  \n<span style='color:#6b7690;font-size:.85rem'>{html.escape(dernier['nom_fichier'] or '')}</span>",
            unsafe_allow_html=True)
        if c_btn.button("Utiliser un autre fichier", key=f"autre_btn_{CID}", width="stretch"):
            st.session_state[f"autre_{CID}"] = True
            st.rerun()
    doc_bytes = dernier["octets"]
else:
    uploaded_file = st.file_uploader(
        "Dépose le fichier Word du dernier CR de ce chantier (.docx)" if not dernier else "Dépose un autre fichier Word (.docx)",
        type=["docx"], key=f"up_{CID}",
    )
    if dernier and st.button("Reprendre le dernier CR enregistré", key=f"reprendre_{CID}"):
        st.session_state.pop(f"autre_{CID}", None)
        st.rerun()
    if uploaded_file:
        doc_bytes = uploaded_file.read()

@st.cache_data(show_spinner=False, max_entries=6)
def analyser_cr(doc_bytes):
    """Lecture du CR précédent, faite une seule fois par fichier (et non à chaque clic)."""
    doc = Document(io.BytesIO(doc_bytes))
    sections = {}
    for i, table in enumerate(doc.tables):
        if len(table.columns) >= 5 and len(table.rows) >= 1:
            en_tete = table.rows[0].cells[0].text.strip()
            if en_tete and len(en_tete) > 2 and "DESIGNATION" not in en_tete.upper():
                sections[f"{en_tete[:60]} (tableau {i+1})"] = i
    num_prec, heure_prec = infos_cr_precedent(doc)
    return (
        sections, num_prec, heure_prec, intervenants_du_chantier(doc),
        apercu_sections(doc, sections), points_ouverts(doc, sections),
        entreprises_connues(doc, sections.values()), len(doc.tables),
        personnes_presence(doc),
    )


if doc_bytes:
    (sections, num_prec, heure_prec, intervenants, apercu, ouverts,
     entreprises, nb_tableaux, personnes) = analyser_cr(doc_bytes)

    st.success(f"✅ {nb_tableaux} tableaux trouvés · {len(sections)} sections détectées")

    # ── Infos CR ─────────────────────────────────────────────────────────────
    etape(2, "Informations du nouveau CR")
    c1, c2, c3 = st.columns(3)
    with c1:
        num_cr = st.text_input(
            "Numéro du CR",
            value=str(num_prec + 1) if num_prec is not None else "",
            placeholder="Ex : 29",
            help=f"CR précédent : N°{num_prec}" if num_prec is not None else None,
        )
    with c2:
        date_cr = st.date_input("Date de la réunion", value=date.today(), format="DD/MM/YYYY")
    with c3:
        # Par défaut : une semaine plus tard, même heure que le RDV précédent
        prochain = st.text_input(
            "Prochain RDV",
            value=formater_rdv(date_cr + timedelta(days=7), heure_prec or "09h00"),
        )

    with st.expander("🖼️ Photo de couverture (facultatif)"):
        st.caption("Sans photo, la couverture du CR précédent est reprise. Fais glisser une photo ici pour la remplacer.")
        photo_couv = st.file_uploader("Nouvelle photo de couverture", type=["jpg", "jpeg", "png", "webp"],
                                      key=f"couv_{CID}", label_visibility="collapsed")
        recadrer_couv = st.radio("Cadrage", ["Remplir le cadre (recadrer)", "Photo entière"], horizontal=True,
                                 key=f"couv_mode_{CID}") == "Remplir le cadre (recadrer)"
        if photo_couv:
            st.image(photo_couv, width=260)

    with st.expander(f"👷 Qui fait quoi — {len(intervenants)} lots / intervenants lus dans le CR"):
        st.caption("Entreprise vide = pas encore désignée. Tu peux corriger ou compléter.")
        intervenants_edites = st.data_editor(
            intervenants,
            num_rows="dynamic",
            width="stretch",
            column_config={
                "lot": st.column_config.TextColumn("Lot / rôle", width="medium"),
                "entreprise": st.column_config.TextColumn("Entreprise", width="large"),
            },
        )
    entreprises_txt = st.text_input(
        "Noms courts utilisés dans la colonne ACTION PAR",
        value=", ".join(entreprises),
        help="L'IA utilise ces noms courts (ex : ROC plutôt que ROC - ROCHEFOLLE CONSTRUCTIONS)",
    )
    repasser_noir = st.checkbox(
        "Repasser en noir les ajouts bleus du CR précédent", value=True
    )
    retards = [(p, n) for p in ouverts if (n := retard_jours(p, date_cr))]
    maj_retards = st.checkbox(
        f"⏰ Mettre à jour les {len(retards)} échéances dépassées (FAIT LE → « RETARD DE n JOURS » ou « RAPPEL n JOURS DE RETARD » en rouge)",
        value=True,
    )
    with st.expander(f"Voir les {len(ouverts)} points ouverts du CR précédent, dont {len(retards)} en retard"):
        st.dataframe(
            [{"Section": p["section"], "Texte": p["texte"], "Action par": p["responsable"],
              "Pour le": p["pour_le"], "Fait le": p["fait_le"],
              "Retard": f"{n} j" if (n := retard_jours(p, date_cr)) else ""} for p in ouverts],
            width="stretch",
        )

    # ── Présence ──────────────────────────────────────────────────────────────
    etape(3, "Présence à la réunion")
    if personnes:
        st.caption("Qui était là ? Les statuts de la dernière réunion sont repris. "
                   "Une absence ajoute 1 au compteur N, qui se cumule d'un CR à l'autre. "
                   "« Représenté » : coché en P, sans absence ajoutée.")
        _cle = hashlib.md5(doc_bytes).hexdigest()[:8]
        presence_editee = st.data_editor(
            [{"Entreprise": p["entreprise"] or p["lot"], "Nom": p["nom"], "Statut": p["statut"], "Absences": p["absences"]}
             for p in personnes],
            key=f"presence_{CID}_{_cle}", hide_index=True, width="stretch",
            disabled=["Entreprise", "Nom", "Absences"],
            column_config={
                "Entreprise": st.column_config.TextColumn("Entreprise", width="large"),
                "Nom": st.column_config.TextColumn("Nom", width="medium"),
                "Statut": st.column_config.SelectboxColumn("Statut", options=STATUTS_PRESENCE, required=True, width="small"),
                "Absences": st.column_config.NumberColumn("Absences (N)", width="small"),
            },
        )
        _n = [r["Statut"] for r in presence_editee]
        st.caption(f"{_n.count('Présent')} présents · {_n.count('Représenté')} représentés · {_n.count('Excusé')} excusés · {_n.count('Absent')} absents")
    else:
        presence_editee = []
        st.info("Aucun tableau de présence trouvé dans ce CR : rien à remplir.")

    # ── Section ───────────────────────────────────────────────────────────────
    etape(4, "Sections du CR")
    if sections:
        st.caption("L'IA range chaque point dans la bonne section : " + " · ".join(sections))
    else:
        st.warning("⚠️ Aucune section détectée.")

    # ── Notes ─────────────────────────────────────────────────────────────────
    etape(5, "Notes brutes")
    notes = st.text_area(
        "Tes notes de réunion (toutes sections confondues) :",
        height=250,
        placeholder="- serbois retard bat3\n- bazzi peinture 80% bat1\n- enedis raccordement prévu 3 avril"
    )

    # ── Génération ────────────────────────────────────────────────────────────
    if st.button("Générer les points avec l'IA", type="primary", width="stretch"):
        if not api_key:
            st.error("⚠️ Entre ta clé API dans la barre latérale")
        elif not notes.strip():
            st.error("⚠️ Saisis tes notes")
        elif not sections:
            st.error("⚠️ Aucune section où insérer les points")
        else:
            import time
            etapes = [
                "Lecture des notes…",
                "Analyse des sections du CR…",
                "Reformulation avec l'IA…",
                "Répartition par section…",
                "Vérification des points ouverts…",
            ]
            barre = st.progress(0, text=etapes[0])
            for i, label in enumerate(etapes[:-1]):
                barre.progress((i + 1) * 15, text=label)
                time.sleep(0.25)
            try:
                client = anthropic.Anthropic(api_key=api_key)
                prompt = f"""Tu es assistant MOE chez MH2O, ingénierie du bâtiment.
Reformule ces notes brutes en points de CR professionnels et range chacun dans la bonne section du CR.

RÈGLES :
- Chaque point = une phrase courte et factuelle
- Noms d'entreprises en MAJUSCULES (SERBOIS, BAZZI, ENEDIS, ROC...)
- Action par : l'entreprise ou l'intervenant qui doit agir (ex : SERBOIS, MH2O)
- Pour le : TOUJOURS rempli, une seule de ces trois valeurs :
  · une date JJ-MM-AA si un délai d'intervention est donné (« pour le 6/11 », « avant vendredi », « sous 8 jours »…)
  · PA si c'est une action à faire par quelqu'un, sans délai donné
  · PM (pour mémoire) si c'est une simple information, sans action à faire
- Fait le : vide si l'action n'est pas entièrement terminée (« reste la façade » = pas fait) ;
  si elle est terminée, la date de réalisation au format JJ-MM-AA quand les notes la précisent (« fait le 20/10 », « fait lundi »…), sinon FAIT
- Le texte ne contient pas le responsable entre parenthèses ; la date d'un événement (réunion, livraison, visite…) reste dans le texte,
  « pour le » vaut PM, PA ou la date limite de l'action demandée
- Section : traite chaque note indépendamment, sans reprendre l'entreprise ou la section de la note précédente
  · une section « Lot … – Entreprise X » seulement si la note concerne cette entreprise ou ce corps d'état
  · une note qui ne vise pas une entreprise précise (réunion échantillons, réunion de coordination, visite, planning général…)
    va dans la section transversale où ce sujet est déjà traité (MOEX, OPC, PLANNING, MOA…) : regarde les derniers points de chaque section
- Entreprises : retrouve-les dans la liste « QUI FAIT QUOI » ci-dessous, même si la note est approximative
- Écris-les avec le nom court déjà utilisé dans le CR (texte et action par) : {entreprises_txt or "aucun"}
  (ex : ROC plutôt que ROC - ROCHEFOLLE CONSTRUCTIONS, 3G plutôt que 3G CONSTRUCTION) ; sinon le nom de la liste
- Si une note désigne un corps d'état (« le peintre », « l'électricien », « le plombier »…), retrouve l'entreprise du lot correspondant
- Si un LOT n'a pas d'entreprise, elle n'est pas encore désignée : n'invente aucun nom, écris « l'entreprise du LOT XX (non désignée) » et mets le lot en action par (ex : LOT 19)
- Pour les lignes sans numéro de lot (concessionnaires : ENEDIS, FRANCE TELECOM, GAZ…), le nom de la ligne désigne l'intervenant (ex : ENEDIS)
- POINTS OUVERTS : si une note fait avancer ou solde un point ouvert listé plus bas, ne crée PAS de nouveau point ;
  ajoute une entrée dans « mises_a_jour » avec l'id du point (seulement pour les points clairement concernés) :
  · fait_le : FAIT, ou la date JJ-MM-AA si les notes la précisent, quand c'est terminé ; EN COURS ou EN ATT pour un simple avancement ; sinon vide (inchangé)
  · pour_le : nouvelle échéance JJ-MM-AA si les notes en donnent une, sinon vide (inchangé ; ne mets pas PM ou PA ici)
  · complement : courte phrase factuelle ajoutée à la fin du texte existant (ex : « ROC indique une livraison le 12-11-26. »), sinon vide

EXEMPLES (texte → action par, pour le, fait le) :
MH2O demande à SERBOIS de transmettre un planning actualisé pour le Bâtiment 3 avant le 06-11-26. → SERBOIS, 06-11-26, (vide)
MH2O demande à ROC de reprendre les réservations du R+2. → ROC, PA, (vide)
Raccordement ENEDIS prévu le 03-04-26, confirmation attendue. → ENEDIS, PM, (vide)
Retouches peinture cage d'escalier A effectuées par BAZZI. → BAZZI, PM, FAIT
Reprise des enduits Bâtiment 2 réalisée par SERBOIS le 20-10-26. → SERBOIS, PM, 20-10-26

QUI FAIT QUOI (lot / rôle → entreprise) :
{chr(10).join("- " + (i.get("lot") or "") + " → " + ((i.get("entreprise") or "").strip() or "NON DÉSIGNÉE") for i in intervenants_edites if i.get("lot"))}

SECTIONS DISPONIBLES (avec leurs derniers points, pour savoir de quoi parle chacune) :
{chr(10).join("- " + nom + "".join(chr(10) + "    · " + pt for pt in apercu[nom]) for nom in sections)}

POINTS OUVERTS DU CR PRÉCÉDENT ([id] section : texte | action par | pour le | fait le) :
{chr(10).join(f"[{p['id']}] {p['section']} : {p['texte'][:200]} | {p['responsable']} | {p['pour_le']} | {p['fait_le']}" for p in ouverts) or "aucun"}

Notes :
{notes}

CR n° : {num_cr} — Date du jour : {JOURS_FR[date_cr.weekday()]} {date_cr.strftime('%d-%m-%y')}"""

                # L'IA remplit un « formulaire » : chaque colonne du tableau séparément.
                # Le format JSON est garanti par l'API (sortie structurée).
                schema = {
                    "type": "object",
                    "properties": {
                        "points": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "section": {"type": "string", "enum": list(sections)},
                                    "texte": {"type": "string"},
                                    "responsable": {"type": "string"},
                                    "pour_le": {"type": "string", "description": "Date JJ-MM-AA si délai donné, PA si action sans délai, PM si simple information"},
                                    "fait_le": {"type": "string", "description": "Vide si pas terminé, date JJ-MM-AA si précisée, sinon FAIT"},
                                },
                                "required": ["section", "texte", "responsable", "pour_le", "fait_le"],
                                "additionalProperties": False,
                            },
                        },
                        "mises_a_jour": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "id": {"type": "string", "enum": [p["id"] for p in ouverts]} if ouverts else {"type": "string"},
                                    "fait_le": {"type": "string", "description": "FAIT, JJ-MM-AA, EN COURS, EN ATT ou vide"},
                                    "pour_le": {"type": "string", "description": "Nouvelle échéance JJ-MM-AA ou vide"},
                                    "complement": {"type": "string", "description": "Phrase ajoutée au texte existant, ou vide"},
                                },
                                "required": ["id", "fait_le", "pour_le", "complement"],
                                "additionalProperties": False,
                            },
                        },
                    },
                    "required": ["points", "mises_a_jour"],
                    "additionalProperties": False,
                }
                msg = client.beta.messages.create(
                    model="claude-sonnet-5-5",
                    max_tokens=16000,
                    output_config={"effort": "low", "format": {"type": "json_schema", "schema": schema}},
                    betas=["server-side-fallback-2026-07-01"],
                    fallbacks="default",
                    messages=[{"role": "user", "content": prompt}]
                )
                if msg.stop_reason == "refusal":
                    barre.empty()
                    st.error("⚠️ L'IA a refusé de traiter ces notes. Reformule-les puis réessaie.")
                elif msg.stop_reason == "max_tokens":
                    barre.empty()
                    st.error("⚠️ Réponse de l'IA tronquée : découpe tes notes en deux et réessaie.")
                else:
                    texte_json = next(b.text for b in msg.content if b.type == "text")
                    reponse = json.loads(texte_json)
                    st.session_state.pop("points_edites", None)
                    st.session_state.pop("maj_editees", None)
                    par_id = {p["id"]: p for p in ouverts}
                    st.session_state.update({
                        "points": reponse["points"],
                        "ouverts": ouverts,
                        "mises_a_jour": [
                            {"id": m["id"], "section": par_id[m["id"]]["section"], "texte": par_id[m["id"]]["texte"],
                             "fait_le": m["fait_le"], "pour_le": m["pour_le"], "complement": m["complement"]}
                            for m in reponse["mises_a_jour"] if m["id"] in par_id
                        ],
                        "sections": sections,
                        "num_cr": num_cr,
                        "date_cr": date_cr,
                        "prochain": prochain,
                        "doc_bytes": doc_bytes,
                    })
                    barre.progress(100, text="✅ Points générés !")
                    time.sleep(0.5)
                    barre.empty()
            except Exception as e:
                barre.empty()
                st.error(f"Erreur API : {e}")

    # ── Résultat & export ─────────────────────────────────────────────────────
    if "points" in st.session_state:
        etape(6, "Points générés")
        st.caption("Vérifie et corrige chaque point. Tu peux modifier le texte, changer la section, ou supprimer un point.")

        # Initialiser la liste éditable en session si besoin
        if "points_liste" not in st.session_state or st.session_state.get("_points_source") != id(st.session_state["points"]):
            st.session_state["points_liste"] = [dict(p) for p in st.session_state["points"]]
            st.session_state["_points_source"] = id(st.session_state["points"])

        pts = st.session_state["points_liste"]
        sections_opts = list(st.session_state["sections"])
        a_supprimer = None

        for j, pt in enumerate(pts):
            with st.container(border=True):
                c_sec, c_del = st.columns([6, 1])
                # Section (selectbox)
                idx_sec = sections_opts.index(pt["section"]) if pt["section"] in sections_opts else 0
                pt["section"] = c_sec.selectbox(
                    "Section", sections_opts, index=idx_sec,
                    key=f"pt_sec_{j}", label_visibility="collapsed"
                )
                if c_del.button("✕", key=f"pt_del_{j}", help="Supprimer ce point"):
                    a_supprimer = j

                # Texte (pleine largeur)
                pt["texte"] = st.text_area(
                    "Texte", value=pt.get("texte", ""), height=68,
                    key=f"pt_txt_{j}", label_visibility="collapsed",
                    placeholder="Description du point…"
                )
                ca, cp, cf = st.columns(3)
                pt["responsable"] = ca.text_input(
                    "Action par", value=pt.get("responsable", ""), key=f"pt_resp_{j}"
                )
                pt["pour_le"] = cp.text_input(
                    "Pour le", value=pt.get("pour_le", ""), key=f"pt_pour_{j}",
                    placeholder="PM / PA / JJ-MM-AA",
                    help="PM = simple information · PA = action à faire · ou la date limite si un délai est donné"
                )
                pt["fait_le"] = cf.text_input(
                    "Fait le", value=pt.get("fait_le", ""), key=f"pt_fait_{j}",
                    placeholder="Vide / FAIT / JJ-MM-AA"
                )

        if a_supprimer is not None:
            pts.pop(a_supprimer)
            st.rerun()

        if st.button("➕ Ajouter un point manuellement"):
            pts.append({"section": sections_opts[0], "texte": "", "responsable": "", "pour_le": "PA", "fait_le": ""})
            st.rerun()

        points_edites = pts

        maj_editees = []
        if st.session_state.get("mises_a_jour"):
            st.markdown("#### 🔄 Mises à jour des points du CR précédent")
            st.caption("Ces points existants seront complétés en bleu. Supprime une ligne pour ignorer la mise à jour.")
            maj_editees = st.data_editor(
                st.session_state["mises_a_jour"],
                key="maj_editees",
                num_rows="dynamic",
                width="stretch",
                column_order=["section", "texte", "fait_le", "pour_le", "complement"],
                disabled=["section", "texte"],
                column_config={
                    "section": st.column_config.TextColumn("Section", width="small"),
                    "texte": st.column_config.TextColumn("Point existant", width="large"),
                    "fait_le": st.column_config.TextColumn("Fait le", width="small", help="FAIT, JJ-MM-AA, EN COURS, EN ATT ou vide"),
                    "pour_le": st.column_config.TextColumn("Nouvelle échéance", width="small", help="Date limite JJ-MM-AA (laisser vide si inchangée)"),
                    "complement": st.column_config.TextColumn("Complément ajouté au texte", width="large"),
                },
            )

        etape(7, "Générer le Word")
        if st.button("Créer le nouveau CR Word", type="primary", width="stretch"):
            with st.spinner("Insertion dans le document..."):
                try:
                    doc2 = Document(io.BytesIO(st.session_state["doc_bytes"]))
                    num = st.session_state["num_cr"]
                    dt = st.session_state["date_cr"]
                    rdv = st.session_state["prochain"]
                    smap = st.session_state["sections"]
                    date_cr_fmt = dt.strftime("%d-%m-%y")  # format du CR : 28-10-26

                    # Jours en français pour le titre
                    date_titre = f"{JOURS_FR[dt.weekday()]} {dt.day} {MOIS_FR[dt.month - 1]} {dt.year}"

                    # Avant d'ajouter le nouveau bleu, l'ancien passe en noir
                    if repasser_noir:
                        nb_noir = repasser_en_noir(doc2)
                        st.info(f"🖤 {nb_noir} passages bleus du CR précédent repassés en noir")

                    if photo_couv is not None:
                        if remplacer_couverture(doc2, photo_couv.getvalue(), recadrer_couv):
                            st.info("🖼️ Photo de couverture remplacée")
                        else:
                            st.warning("Aucune photo de couverture trouvée dans le CR : elle n'a pas été remplacée.")

                    nb_pres = appliquer_presence(doc2, personnes, [r["Statut"] for r in presence_editee]) if presence_editee else 0

                    # Points ouverts : retards recalculés, puis mises à jour validées (prioritaires)
                    ouverts_par_id = {p["id"]: p for p in st.session_state.get("ouverts", [])}
                    nb_retards = 0
                    if maj_retards:
                        for p in ouverts_par_id.values():
                            if n := retard_jours(p, dt):
                                maj_cellule(doc2, p["id"], "fait_le", libelle_retard(p, n), couleur=ROUGE)
                                nb_retards += 1
                    nb_maj = 0
                    for m in maj_editees:
                        if m.get("id") not in ouverts_par_id:
                            continue
                        modifie = False
                        for role in ("fait_le", "pour_le"):
                            valeur = (m.get(role) or "").strip().replace("/", "-")
                            if valeur:
                                maj_cellule(doc2, m["id"], role, valeur)
                                modifie = True
                        complement = (m.get("complement") or "").strip()
                        if complement:
                            maj_cellule(doc2, m["id"], "texte", complement, ajouter=True)
                            modifie = True
                        nb_maj += modifie

                    for para in tous_les_paragraphes(doc2):
                        txt = para.text.upper()

                        # Mise à jour numéro + date dans le titre principal
                        # Travail sur le texte complet : Word découpe souvent le titre en plusieurs runs
                        if "CR DE REUNION" in txt or "CR DE RÉUNION" in txt:
                            full_text = para.text
                            new_text = full_text
                            # Remplacer le numéro (N°28 → N°{num})
                            if num:
                                new_text = re.sub(r'N°\s*\d+', f'N°{num}', new_text)
                            # Remplacer "MARDI 20 OCTOBRE 2026" (avec ou sans DU devant)
                            new_text = re.sub(
                                r'(LUNDI|MARDI|MERCREDI|JEUDI|VENDREDI|SAMEDI|DIMANCHE)\s+\d{1,2}\s+\w+\s+\d{4}',
                                date_titre, new_text, flags=re.IGNORECASE
                            )
                            if new_text != full_text:
                                remplacer_texte_paragraphe(para, new_text)

                        # Plannings « POINTE AU jj-mm-aa » : date de la réunion du CR préparé
                        if "POINTE AU" in txt and "PLANNING" in txt:
                            full_text = para.text
                            new_text = re.sub(
                                r'(POINTE\s+AU\s+)\d{1,2}[-/.]\d{1,2}[-/.]\d{2,4}',
                                lambda m: m.group(1) + date_cr_fmt,
                                full_text, flags=re.IGNORECASE
                            )
                            if new_text != full_text:
                                remplacer_texte_paragraphe(para, new_text)

                        # Mise à jour prochain RDV
                        if "PROCHAIN RDV" in txt and rdv:
                            full_text = para.text
                            # Remplacer tout ce qui suit "le "
                            new_text = re.sub(
                                r'(?<=\ble\s).*',
                                rdv, full_text, flags=re.IGNORECASE | re.DOTALL
                            )
                            if new_text == full_text:
                                # Fallback : depuis le premier jour de semaine
                                new_text = re.sub(
                                    r'(LUNDI|MARDI|MERCREDI|JEUDI|VENDREDI|SAMEDI|DIMANCHE).*',
                                    rdv, full_text, flags=re.IGNORECASE | re.DOTALL
                                )
                            if new_text != full_text:
                                remplacer_texte_paragraphe(para, new_text)

                    # Insertion dans le tableau
                    nb_ajouts = 0
                    modeles = {}  # une ligne d'origine par tableau, choisie avant tout ajout
                    for point in points_edites:
                        texte = (point.get("texte") or "").strip()
                        if not texte or point.get("section") not in smap:
                            continue
                        table = doc2.tables[smap[point["section"]]]
                        modele = modeles.setdefault(smap[point["section"]], ligne_modele(table))
                        cells = ajouter_ligne(table, modele)
                        roles = colonnes_du_tableau(table, len(cells))
                        valeurs = {
                            "texte": texte,
                            "responsable": (point.get("responsable") or "").strip(),
                            "note_le": date_cr_fmt,
                            "pour_le": (lambda v: v.upper() if v.upper() in ("PM", "PA") else v)((point.get("pour_le") or "").strip().replace("/", "-")),
                            "fait_le": (point.get("fait_le") or "").strip().replace("/", "-"),
                        }
                        # Toutes les cellules copiées sont vidées, puis remplies selon leur colonne
                        for i, cell in enumerate(cells):
                            role = next((r for r, idx in roles.items() if idx == i), None)
                            ecrire_dans_cellule(cell, valeurs.get(role, ""), gras_majuscules=(role == "texte"))
                        nb_ajouts += 1

                    output = io.BytesIO()
                    doc2.save(output)
                    octets = output.getvalue()
                    nom = f"CR_CHANTIER_N{num}_{dt.strftime('%d-%m-%Y')}.docx"
                    try:
                        chantiers.enregistrer_cr(CID, num, dt, nom, octets)
                        sauv = "Enregistré dans ce chantier : il sera repris automatiquement pour le prochain CR."
                    except Exception as e:
                        sauv = f"⚠️ Non enregistré dans le chantier ({str(e)[:150]}). Télécharge-le quand même."
                    st.session_state["cr_genere"] = {
                        "nom": nom, "octets": octets, "sauv": sauv,
                        "resume": f"{nb_pres} personnes pointées, {nb_ajouts} nouveaux points, {nb_maj} points mis à jour, {nb_retards} retards recalculés.",
                    }

                except Exception as e:
                    st.error(f"Erreur : {e}")
                    import traceback
                    st.code(traceback.format_exc())

        if "cr_genere" in st.session_state:
            g = st.session_state["cr_genere"]
            with st.container(border=True):
                st.markdown(f"**CR généré** · {g['resume']}")
                st.caption(g["sauv"])
                st.download_button(
                    f"Télécharger {g['nom']}", data=g["octets"], file_name=g["nom"], key="dl_cr",
                    mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    width="stretch",
                )

else:
    st.info("Dépose le Word du dernier CR de ce chantier pour commencer. Les CR suivants seront repris automatiquement.")

chantiers.supprimer_chantier_ui(chantier)
