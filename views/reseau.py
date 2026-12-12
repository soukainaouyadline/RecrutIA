# -*- coding: utf-8 -*-
import math

import plotly.graph_objects as go
import streamlit as st

import services
from ui import theme
from ui.theme import COBALT, ENCRE, LIGNE, SAFRAN, chips, e, html

d = services.donnees()
df_cv, df_of = d["df_cv"], d["df_of"]

theme.titre_page("Qui connaît qui ?",
                 "Le réseau professionnel révèle les candidats recommandables par quelqu'un de l'entreprise, "
                 "ou joignables par une chaîne de connaissances.")

stats, src = services.stats_reseau()
noeuds = stats["noeuds"]
k1, k2, k3, k4 = st.columns(4)
with k1:
    theme.kpi(f"{noeuds.get('Candidat', 0):,}".replace(",", "\u202f"), "Candidats dans le réseau")
with k2:
    theme.kpi(f"{noeuds.get('Entreprise', 0):,}".replace(",", "\u202f"), "Entreprises")
with k3:
    theme.kpi(f"{noeuds.get('Compétence', noeuds.get('Competence', 0)):,}".replace(",", "\u202f"), "Compétences")
with k4:
    theme.kpi(f"{stats['relations']:,}".replace(",", "\u202f"), "Liens de connaissance")
st.write("")

lib_cv = {r.id: f"{r.nom} · {r.titre} · {r.ville}" for r in df_cv.itertuples()}
lib_of = {r.id: f"{r.titre} · {r.entreprise} · {r.ville}" for r in df_of.itertuples()}

onglet1, onglet2, onglet3 = st.tabs(["Recommandations par contact", "Contacts d'un candidat", "Chemin entre deux candidats"])

# --- 1. Cooptation -------------------------------------------------------------
with onglet1:
    st.markdown("Candidats qui **connaissent quelqu'un ayant déjà travaillé** dans l'entreprise qui recrute.")
    a, b, c = st.columns([3, 1.2, 1.2], vertical_alignment="bottom")
    offre_id = a.selectbox("Offre", list(lib_of), format_func=lib_of.get, key="r_offre")
    meme = b.toggle("Même domaine", value=True, help="Ne garder que les candidats du domaine de l'offre.")
    limite = c.number_input("Nombre max", 3, 30, 8)
    lignes, source = services.cooptation(offre_id, int(limite), meme)
    entreprise = services.offre_par_id(offre_id)["entreprise"]
    if not lignes:
        st.info(f"Personne ne connaît d'ancien de {entreprise} pour ces critères. "
                "Décochez « Même domaine » pour élargir.")
    for l in lignes:
        html(f"<div class='carte' style='margin-bottom:.6rem'>"
             f"<div style='display:flex;justify-content:space-between;gap:1rem;align-items:flex-start'>"
             f"<div><div class='nom' style='font-family:Bricolage Grotesque,sans-serif;font-weight:700;font-size:1.1rem'>"
             f"{e(l['nom'])}</div><div style='color:#4A5F73;font-size:.9rem;margin-bottom:.5rem'>{e(l['titre'])}</div>"
             f"{chips(l['contacts'], 'neutre', limite=6)}</div>"
             f"<span class='badge reseau'>{l['nb']} contact{'s' if l['nb'] > 1 else ''} chez {e(entreprise)}</span>"
             f"</div></div>")
    st.caption(f"Source : {source}")

# --- 2. Contacts d'un candidat ------------------------------------------------
with onglet2:
    cv_id = st.selectbox("Candidat", list(lib_cv), format_func=lib_cv.get, key="r_cv")
    liste, source = services.contacts(cv_id)
    centre = services.cv_par_id(cv_id)
    g, dr = st.columns([3, 2], gap="large")
    with g:
        if not liste:
            st.info("Ce candidat n'a pas encore de contact dans le réseau.")
        else:
            n = len(liste)
            anneaux = [liste[i::2] for i in range(2)] if n > 10 else [liste]
            xs, ys, noms, titres = [], [], [], []
            traits_x, traits_y = [], []
            for rayon, groupe in zip([1.0, 1.9], anneaux):
                for i, p in enumerate(groupe):
                    angle = 2 * math.pi * i / max(len(groupe), 1) + (0.3 if rayon > 1 else 0)
                    x, y = rayon * math.cos(angle), rayon * math.sin(angle)
                    xs.append(x); ys.append(y); noms.append(p["nom"]); titres.append(p["titre"])
                    traits_x += [0, x, None]; traits_y += [0, y, None]
            fig = go.Figure()
            fig.add_scatter(x=traits_x, y=traits_y, mode="lines", line=dict(color=LIGNE, width=1.6), hoverinfo="skip")
            etiquettes = noms if n <= 10 else None
            fig.add_scatter(x=xs, y=ys, mode="markers+text" if etiquettes else "markers", text=etiquettes,
                            textposition="top center", textfont=dict(size=12, color=ENCRE),
                            customdata=list(zip(noms, titres)),
                            hovertemplate="<b>%{customdata[0]}</b><br>%{customdata[1]}<extra></extra>",
                            marker=dict(size=16, color=COBALT, line=dict(color="#fff", width=2)))
            fig.add_scatter(x=[0], y=[0], mode="markers+text", text=[centre["nom"]], textposition="bottom center",
                            hoverinfo="skip", textfont=dict(size=13, color=ENCRE),
                            marker=dict(size=30, color=SAFRAN, line=dict(color="#fff", width=3)))
            borne = 1.45 if len(anneaux) == 1 else 2.3
            fig.update_xaxes(visible=False, range=[-borne, borne])
            fig.update_yaxes(visible=False, scaleanchor="x", range=[-borne, borne])
            theme.style_graphique(fig, 460)
            fig.update_layout(showlegend=False, margin=dict(l=0, r=0, t=0, b=0))
            st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    with dr:
        theme.titre_bloc(f"{len(liste)} contact{'s' if len(liste) > 1 else ''}",
                         f"{centre['titre']} · {centre['ville']}")
        for p in liste:
            html(f"<div style='padding:.45rem 0;border-bottom:1px solid #D9E1E8'><b>{e(p['nom'])}</b>"
                 f"<br><span style='color:#4A5F73;font-size:.88rem'>{e(p['titre'])}</span></div>")
        st.caption(f"Source : {source}")

# --- 3. Chemin ----------------------------------------------------------------
with onglet3:
    ids = list(lib_cv)
    a, b = st.columns(2)
    depart = a.selectbox("De", ids, index=0, format_func=lib_cv.get, key="r_dep")
    arrivee = b.selectbox("À", ids, index=min(250, len(ids) - 1), format_func=lib_cv.get, key="r_arr")
    degres_max = st.slider("Nombre maximum d'étapes", 1, 8, 6)
    if st.button("Chercher le chemin", type="primary"):
        if depart == arrivee:
            st.warning("Choisissez deux candidats différents.")
        else:
            res, source = services.chemin(depart, arrivee, degres_max)
            if not res:
                st.error(f"Aucun chemin en moins de {degres_max} étapes. Augmentez le maximum.")
            else:
                n = res["degres"]
                st.success(f"{n} étape{'s' if n > 1 else ''} séparent ces deux candidats.")
                morceaux = []
                for i, cid in enumerate(res["ids"]):
                    c = services.cv_par_id(cid) or {}
                    classe = "noeud bout" if i in (0, len(res["ids"]) - 1) else "noeud"
                    morceaux.append(f"<div class='{classe}'>{e(res['noms'][i])}<small>{e(c.get('titre', ''))}</small></div>")
                html("<div class='lien'>" + "<span class='fleche'>→</span>".join(morceaux) + "</div>")
                st.caption(f"Source : {source}")
