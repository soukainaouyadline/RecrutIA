# -*- coding: utf-8 -*-
import plotly.graph_objects as go
import streamlit as st

import services
from ui import theme
from ui.theme import COBALT, ENCRE, ENCRE_2, LIGNE, SAFRAN, html

# Coordonnées (latitude, longitude) des villes du jeu de données
VILLES = {
    "Agadir": (30.43, -9.60), "Al Hoceima": (35.25, -3.94), "Casablanca": (33.57, -7.59),
    "Fès": (34.03, -5.00), "Kénitra": (34.26, -6.58), "Marrakech": (31.63, -7.98),
    "Meknès": (33.89, -5.55), "Mohammedia": (33.69, -7.38), "Nador": (35.17, -2.93),
    "Oujda": (34.69, -1.91), "Rabat": (34.02, -6.84), "Tanger": (35.76, -5.83),
    "Taza": (34.21, -4.01), "Tétouan": (35.58, -5.37),
}


def nombre(n):
    return f"{int(n):,}".replace(",", "\u202f")


d = services.donnees()
df_cv, df_of = d["df_cv"], d["df_of"]

theme.titre_page(
    "Le bon profil pour chaque poste, en quelques millisecondes",
    f"{nombre(len(df_of))} offres et {nombre(len(df_cv))} CV au Maroc. Les profils sont comparés par le sens "
    "du texte, puis départagés par leur réseau de contacts dans l'entreprise qui recrute.")

# --- Indicateurs -------------------------------------------------------------
top_domaine = df_of["domaine"].value_counts().index[0]
top_ville = df_of["ville"].value_counts().index[0]
salaire = df_of["salaire_mad"].dropna().median()
c1, c2, c3, c4 = st.columns(4)
with c1:
    theme.kpi(nombre(len(df_cv)), "Candidats", f"Médiane : {df_cv['experience'].median():.0f} ans d'expérience")
with c2:
    theme.kpi(nombre(len(df_of)), "Offres", f"Salaire médian : {nombre(salaire)} MAD")
with c3:
    theme.kpi(df_of["domaine"].nunique(), "Domaines", f"Le plus actif : {top_domaine}")
with c4:
    theme.kpi(df_of["ville"].nunique(), "Villes", f"Le plus d'offres : {top_ville}")

# --- Accès direct au matching -----------------------------------------------
st.write("")
libelles = {r.id: f"{r.titre} · {r.entreprise} · {r.ville}" for r in df_of.itertuples()}
with st.container(border=True):
    a, b = st.columns([4, 1.3], vertical_alignment="bottom")
    choix = a.selectbox("Choisir une offre à pourvoir", list(libelles), format_func=libelles.get, key="accueil_offre")
    if b.button("Trouver les profils", type="primary", use_container_width=True):
        st.session_state["offre_id"] = choix
        st.switch_page("views/matching.py")

# --- Carte des villes -------------------------------------------------------
gauche, droite = st.columns([3, 2], gap="large")
with gauche:
    theme.titre_bloc("Où recrute-t-on, et où sont les candidats ?",
                     "La taille d'une bulle compte les offres. En orange, les villes où chaque offre a le moins de candidats.")
    par_ville = df_of.groupby("ville").size().rename("offres").to_frame().join(
        df_cv.groupby("ville").size().rename("candidats")).fillna(0).reset_index()
    par_ville["ratio"] = par_ville["candidats"] / par_ville["offres"].clip(lower=1)
    par_ville["lat"] = par_ville["ville"].map(lambda v: VILLES.get(v, (None, None))[0])
    par_ville["lon"] = par_ville["ville"].map(lambda v: VILLES.get(v, (None, None))[1])
    carte = par_ville.dropna(subset=["lat"])
    position = {"Rabat": "bottom right", "Kénitra": "top center", "Mohammedia": "top left",
                "Casablanca": "bottom left", "Tanger": "top left", "Tétouan": "bottom right"}
    mediane = carte["ratio"].median()
    taille_ref = 2.0 * carte["offres"].max() / (34 ** 2)
    fig = go.Figure()
    for nom, couleur, masque in (
            ("Peu de candidats par offre", SAFRAN, carte["ratio"] <= mediane),
            ("Beaucoup de candidats par offre", COBALT, carte["ratio"] > mediane)):
        sub = carte[masque]
        fig.add_scatter(
            x=sub["lon"], y=sub["lat"], mode="markers+text", name=nom, text=sub["ville"],
            textposition=[position.get(v, "top center") for v in sub["ville"]],
            textfont=dict(size=12, color=ENCRE_2),
            customdata=sub[["offres", "candidats", "ratio"]].values,
            hovertemplate="<b>%{text}</b><br>%{customdata[0]:.0f} offres<br>%{customdata[1]:.0f} candidats"
                          "<br>%{customdata[2]:.1f} candidats par offre<extra></extra>",
            marker=dict(size=sub["offres"], sizemode="area", sizeref=taille_ref, color=couleur, opacity=0.88,
                        line=dict(color="#fff", width=2)))
    fig.update_xaxes(visible=False, range=[-10.8, -1.0])
    fig.update_yaxes(visible=False, scaleanchor="x", scaleratio=1.2, range=[29.6, 36.6])
    theme.style_graphique(fig, 430)
    fig.update_layout(margin=dict(l=0, r=0, t=34, b=0))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

with droite:
    theme.titre_bloc("Offres et profils par domaine", "Où le marché est-il le plus tendu ?")
    o = df_of["domaine"].value_counts()
    c = df_cv["domaine"].value_counts().reindex(o.index)
    fig = go.Figure()
    fig.add_bar(y=o.index, x=o.values, name="Offres", orientation="h", marker_color=COBALT)
    fig.add_bar(y=c.index, x=c.values, name="Candidats", orientation="h", marker_color=SAFRAN)
    fig.update_layout(barmode="group", bargap=0.35, yaxis=dict(autorange="reversed"))
    theme.style_graphique(fig, 430)
    fig.update_layout(margin=dict(l=0, r=0, t=34, b=0))
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})

# --- Demande vs profils par compétence ---------------------------------------
theme.titre_bloc("Compétences les plus demandées face aux profils disponibles",
                 "Pour chacune : la part des offres qui l'exigent et la part des candidats qui la maîtrisent.")
demande = df_of["competences"].explode().value_counts() / len(df_of) * 100
profils = df_cv["competences"].explode().value_counts() / len(df_cv) * 100
top = demande.head(10).to_frame("demande").join(profils.rename("profils")).fillna(0).iloc[::-1]
fig = go.Figure()
for nom, ligne in top.iterrows():
    fig.add_shape(type="line", x0=ligne["profils"], x1=ligne["demande"], y0=nom, y1=nom, layer="below",
                  line=dict(color=LIGNE, width=3))
fig.add_scatter(x=top["demande"], y=top.index, mode="markers", name="Part des offres",
                marker=dict(size=13, color=COBALT, line=dict(color="#fff", width=2)))
fig.add_scatter(x=top["profils"], y=top.index, mode="markers", name="Part des candidats",
                marker=dict(size=13, color=SAFRAN, line=dict(color="#fff", width=2)))
fig.update_xaxes(ticksuffix=" %", title=None)
theme.style_graphique(fig, 400)
st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
st.caption(f"Source des données : {d['source']}")
