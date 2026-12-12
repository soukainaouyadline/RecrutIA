# -*- coding: utf-8 -*-
"""
ui/theme.py - Identité visuelle et composants réutilisables.

Palette « bleu de Chefchaouen » : encre bleu profond, cobalt, safran, jade.
Typographie : Bricolage Grotesque (titres) + IBM Plex Sans (texte).
"""

from html import escape

import streamlit as st

# Palette
PAPIER = "#F2F5F7"
ENCRE = "#0E2237"
ENCRE_2 = "#4A5F73"
LIGNE = "#D9E1E8"
COBALT = "#1B5FC1"
CIEL = "#DCE9FA"
SAFRAN = "#E8A917"
JADE = "#1E8F6B"
ROSE = "#C4455B"
SERIE = [COBALT, SAFRAN, JADE, "#7FB0F2", ROSE, "#5B7A99"]

LOGO = ("<svg viewBox='0 0 40 40' width='38' height='38'>"
        "<rect x='8' y='8' width='24' height='24' rx='1' fill='none' stroke='#E8A917' stroke-width='2.2'/>"
        "<rect x='8' y='8' width='24' height='24' rx='1' fill='none' stroke='#7FB0F2' stroke-width='2.2' "
        "transform='rotate(45 20 20)'/><circle cx='20' cy='20' r='3.2' fill='#E8A917'/></svg>")

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,600;12..96,700;12..96,800&family=IBM+Plex+Sans:wght@400;500;600&display=swap');
:root {{
  --papier:{PAPIER}; --encre:{ENCRE}; --encre2:{ENCRE_2}; --ligne:{LIGNE};
  --cobalt:{COBALT}; --ciel:{CIEL}; --safran:{SAFRAN}; --jade:{JADE}; --rose:{ROSE};
}}
.stApp, .stApp p, .stApp label, .stApp input, .stApp textarea, .stApp button, .stApp li, .stApp td, .stApp th,
[data-testid="stMarkdownContainer"], [data-baseweb] {{ font-family:'IBM Plex Sans',system-ui,sans-serif; }}
span[data-testid="stIconMaterial"] {{ font-family:'Material Symbols Rounded' !important; }}
img[data-testid="stLogo"] {{ height:2.6rem !important; max-width:none !important; }}
.stApp {{ background:var(--papier); color:var(--encre); }}
h1,h2,h3,h4 {{ font-family:'Bricolage Grotesque','IBM Plex Sans',sans-serif !important; color:var(--encre);
  letter-spacing:-0.02em; }}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {{ display:none !important; }}
header[data-testid="stHeader"] {{ background:transparent; }}
.block-container {{ padding-top:2.2rem; padding-bottom:4rem; max-width:1240px; }}

/* Barre latérale */
section[data-testid="stSidebar"] {{ background:var(--encre); border-right:0; }}
section[data-testid="stSidebar"] * {{ color:#C9D6E3; }}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a {{ border-radius:8px; margin:2px 0; padding:.35rem .6rem; }}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a span {{ font-weight:500; }}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a:hover {{ background:rgba(255,255,255,.07); }}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] {{ background:rgba(127,176,242,.18); }}
section[data-testid="stSidebar"] [data-testid="stSidebarNav"] a[aria-current="page"] span {{ color:#fff; }}
section[data-testid="stSidebar"] code {{ background:rgba(255,255,255,.12); color:#fff; }}
section[data-testid="stSidebar"] hr {{ border-color:rgba(255,255,255,.12); }}
section[data-testid="stSidebar"] .pastille {{ background:rgba(255,255,255,.07); border-color:rgba(255,255,255,.14); }}
section[data-testid="stSidebar"] .pastille.on i {{ background:#4CC9A0; }}

/* Boutons, onglets, champs */
button[data-testid="baseButton-primary"] {{ background:var(--cobalt); border:0; border-radius:10px; font-weight:600;
  padding:.55rem 1.3rem; box-shadow:0 1px 0 rgba(14,34,55,.15); }}
button[data-testid="baseButton-primary"]:hover {{ background:#154c9b; }}
button[data-testid="baseButton-secondary"] {{ border-radius:10px; border:1px solid var(--ligne); background:#fff; }}
button[data-baseweb="tab"] {{ font-weight:500; padding:.55rem 1rem; }}
div[data-baseweb="select"] > div, div[data-baseweb="input"] > div, textarea {{ border-radius:10px !important; }}
[data-testid="stExpander"] {{ border:1px solid var(--ligne); border-radius:12px; background:#fff; }}
[data-testid="stForm"] {{ border:1px solid var(--ligne); border-radius:14px; background:#fff; padding:1.4rem; }}

/* Composants */
.page-titre {{ font-family:'Bricolage Grotesque',sans-serif; font-weight:800; font-size:2.35rem; line-height:1.08;
  letter-spacing:-0.03em; margin:0 0 .35rem; color:var(--encre); max-width:760px; }}
.page-sous {{ color:var(--encre2); font-size:1.05rem; max-width:680px; margin:0 0 1.6rem; line-height:1.5; }}
.bloc-titre {{ font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:1.25rem; margin:2rem 0 .2rem; }}
.bloc-sous {{ color:var(--encre2); font-size:.93rem; margin:0 0 .8rem; }}
.kpi {{ background:#fff; border:1px solid var(--ligne); border-radius:14px; padding:1rem 1.2rem; min-height:132px; }}
.kpi .v {{ font-family:'Bricolage Grotesque',sans-serif; font-weight:800; font-size:2.1rem; letter-spacing:-0.03em;
  line-height:1.1; font-variant-numeric:tabular-nums; }}
.kpi .l {{ color:var(--encre2); font-size:.9rem; margin-top:.15rem; }}
.kpi .n {{ color:var(--jade); font-size:.82rem; margin-top:.35rem; font-weight:500; }}
.carte {{ background:#fff; border:1px solid var(--ligne); border-radius:14px; padding:1.2rem 1.4rem; }}
.chip {{ display:inline-block; padding:.18rem .62rem; margin:0 .3rem .35rem 0; border-radius:999px; font-size:.82rem;
  font-weight:500; border:1px solid var(--ligne); background:#fff; color:var(--encre2); }}
.chip.ok {{ background:var(--cobalt); border-color:var(--cobalt); color:#fff; }}
.chip.manque {{ background:#fff; border:1px dashed var(--rose); color:var(--rose); }}
.chip.neutre {{ background:var(--ciel); border-color:var(--ciel); color:var(--encre); }}
.pastille {{ display:inline-flex; align-items:center; gap:.4rem; padding:.22rem .7rem; border-radius:999px;
  font-size:.82rem; font-weight:500; background:#fff; border:1px solid var(--ligne); margin:0 .4rem .4rem 0; }}
.pastille i {{ width:8px; height:8px; border-radius:50%; background:#9AA9B8; display:inline-block; }}
.pastille.on i {{ background:var(--jade); box-shadow:0 0 0 3px rgba(30,143,107,.18); }}
.pastille.demo i {{ background:var(--safran); box-shadow:0 0 0 3px rgba(232,169,23,.2); }}
.badge {{ display:inline-block; padding:.2rem .65rem; border-radius:8px; font-size:.8rem; font-weight:600; }}
.badge.hit {{ background:#DDF3EA; color:#14694D; }}
.badge.miss {{ background:#FBEFD0; color:#8A6205; }}
.badge.reseau {{ background:var(--ciel); color:#134A99; }}
.offre {{ background:var(--encre); color:#E8EEF4; border-radius:16px; padding:1.5rem 1.7rem; }}
.offre h3 {{ color:#fff; margin:0 0 .15rem; font-size:1.55rem; }}
.offre .meta {{ color:#9FB4C9; font-size:.95rem; margin-bottom:.9rem; }}
.offre .chip {{ background:rgba(255,255,255,.08); border-color:rgba(255,255,255,.18); color:#DCE7F2; }}
.offre .sal {{ font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:1.3rem; color:var(--safran); }}
.cand {{ display:grid; grid-template-columns:64px 92px 1fr auto; gap:1.1rem; align-items:center; background:#fff;
  border:1px solid var(--ligne); border-radius:16px; padding:1.1rem 1.4rem; margin-bottom:.2rem; }}
.cand.premier {{ border:1.5px solid var(--cobalt); box-shadow:0 8px 24px -14px rgba(27,95,193,.55); }}
.cand .rang {{ font-family:'Bricolage Grotesque',sans-serif; font-weight:800; font-size:3rem; color:var(--ligne);
  line-height:1; text-align:center; }}
.cand.premier .rang {{ color:var(--cobalt); }}
.cand .nom {{ font-family:'Bricolage Grotesque',sans-serif; font-weight:700; font-size:1.2rem; }}
.cand .sous {{ color:var(--encre2); font-size:.9rem; margin:.1rem 0 .55rem; }}
.cand .droite {{ text-align:right; min-width:150px; }}
.cand .droite .exp {{ font-size:.85rem; color:var(--encre2); margin-top:.45rem; }}
.etape {{ display:grid; grid-template-columns:1fr 110px 90px; gap:.8rem; padding:.55rem 0; border-bottom:1px solid var(--ligne);
  font-size:.92rem; align-items:center; }}
.etape:last-child {{ border-bottom:0; }}
.etape .s {{ color:var(--encre2); }}
.etape .t {{ text-align:right; font-variant-numeric:tabular-nums; font-weight:600; }}
.lien {{ display:flex; align-items:center; gap:.4rem; flex-wrap:wrap; }}
.noeud {{ background:#fff; border:1.5px solid var(--cobalt); border-radius:12px; padding:.45rem .7rem; font-weight:600; font-size:.88rem; }}
.noeud.bout {{ background:var(--encre); border-color:var(--encre); color:#fff; }}
.noeud small {{ display:block; font-weight:400; color:var(--encre2); font-size:.78rem; }}
.noeud.bout small {{ color:#9FB4C9; }}
.fleche {{ color:var(--safran); font-weight:700; font-size:1.3rem; }}
.archi {{ background:#fff; border:1px solid var(--ligne); border-radius:14px; padding:1.1rem 1.2rem; min-height:250px; }}
.archi h4 {{ margin:.1rem 0 .15rem; font-size:1.1rem; }}
.archi p {{ color:var(--encre2); font-size:.9rem; margin:.2rem 0 .6rem; line-height:1.45; }}
@media (max-width:760px) {{
  .cand {{ grid-template-columns:1fr; }} .cand .droite {{ text-align:left; }} .cand .rang {{ text-align:left; font-size:2rem; }}
  .page-titre {{ font-size:1.8rem; }}
}}
@media (prefers-reduced-motion:reduce) {{ * {{ transition:none !important; animation:none !important; }} }}
</style>
"""


def installer():
    """À appeler une fois par page : injecte le CSS."""
    st.markdown(CSS, unsafe_allow_html=True)


def html(code):
    """Affiche du HTML sur une seule ligne (Markdown casse sur les lignes vides et les retraits)."""
    st.markdown("".join(ligne.strip() for ligne in code.splitlines()), unsafe_allow_html=True)


def e(texte):
    return escape(str(texte if texte is not None else ""))


def titre_page(titre, sous=""):
    html(f"<h1 class='page-titre'>{e(titre)}</h1>" + (f"<p class='page-sous'>{e(sous)}</p>" if sous else ""))


def titre_bloc(titre, sous=""):
    html(f"<div class='bloc-titre'>{e(titre)}</div>" + (f"<div class='bloc-sous'>{e(sous)}</div>" if sous else ""))


def kpi(valeur, libelle, note=""):
    n = f"<div class='n'>{e(note)}</div>" if note else ""
    html(f"<div class='kpi'><div class='v'>{e(valeur)}</div><div class='l'>{e(libelle)}</div>{n}</div>")


def chips(items, style="", limite=None):
    items = list(items)
    if limite and len(items) > limite:
        items = items[:limite] + [f"+{len(items) - limite}"]
    return "".join(f"<span class='chip {style}'>{e(i)}</span>" for i in items)


def pastille(libelle, mode):
    """mode : 'on' (vraie base) ou 'demo'."""
    texte = "connecté" if mode == "on" else "démo"
    return f"<span class='pastille {mode}'><i></i>{e(libelle)} · {texte}</span>"


def anneau(score, taille=92):
    """Anneau SVG de score (0 à 1)."""
    pct = max(0.0, min(1.0, score))
    r, c = 38, 2 * 3.14159 * 38
    couleur = JADE if pct >= 0.75 else COBALT if pct >= 0.55 else SAFRAN
    return (f"<svg width='{taille}' height='{taille}' viewBox='0 0 92 92'>"
            f"<circle cx='46' cy='46' r='{r}' fill='none' stroke='{LIGNE}' stroke-width='9'/>"
            f"<circle cx='46' cy='46' r='{r}' fill='none' stroke='{couleur}' stroke-width='9' stroke-linecap='round' "
            f"stroke-dasharray='{c * pct:.1f} {c:.1f}' transform='rotate(-90 46 46)'/>"
            f"<text x='46' y='53' text-anchor='middle' font-family='Bricolage Grotesque,sans-serif' font-weight='800' "
            f"font-size='23' fill='{ENCRE}'>{round(pct * 100)}</text></svg>")


def style_graphique(fig, hauteur=360):
    fig.update_layout(
        height=hauteur, margin=dict(l=4, r=4, t=30, b=4), paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)", colorway=SERIE,
        font=dict(family="IBM Plex Sans, sans-serif", color=ENCRE, size=13),
        legend=dict(orientation="h", y=1.1, x=0, title=None),
        hoverlabel=dict(font_family="IBM Plex Sans, sans-serif"))
    fig.update_xaxes(gridcolor=LIGNE, zeroline=False, linecolor=LIGNE)
    fig.update_yaxes(gridcolor=LIGNE, zeroline=False, linecolor=LIGNE)
    return fig


def barre_laterale():
    """Marque + mode démo + état des bases (affichée sous la navigation)."""
    import services
    with st.sidebar:
        st.markdown("---")
        st.toggle("Forcer le mode démo", key="mode_demo",
                  help="Utilise les données en mémoire au lieu des 4 bases de données.")
        actif, detail = services.etat(), services.details_etat()
        lignes = "".join(
            pastille(services.LIBELLES[s][0], "on" if actif[s] else "demo") for s in services.SERVICES)
        html(f"<div style='margin-top:.6rem'>{lignes}</div>")
        if not any(actif.values()):
            st.caption("Aucune base détectée : l'interface tourne sur des données en mémoire. "
                       "Lancez `docker compose up -d` puis `python seed_db.py` pour passer en mode réel.")
