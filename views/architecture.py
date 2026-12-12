# -*- coding: utf-8 -*-
import plotly.graph_objects as go
import streamlit as st

import services
from ui import theme
from ui.theme import COBALT, SAFRAN, e, html

theme.titre_page("Quatre bases, un seul parcours",
                 "Chaque base fait ce qu'elle fait de mieux. Cette page montre leur rôle, leur état, "
                 "et ce que le cache apporte en temps de réponse.")

actif, detail = services.etat(), services.details_etat()
ROLES = {
    "mongo": "Conserve les CV et les offres tels quels, avec leurs listes de compétences et d'expériences.",
    "chroma": "Transforme chaque texte en vecteur pour retrouver les profils au sens proche, même avec d'autres mots.",
    "redis": "Mémorise les résultats pendant 10 minutes : une même recherche n'est pas refaite.",
    "neo4j": "Relie candidats, écoles, entreprises et compétences pour suivre qui connaît qui.",
}
colonnes = st.columns(4, gap="medium")
for col, s in zip(colonnes, services.SERVICES):
    nom, sous = services.LIBELLES[s]
    with col:
        html(f"<div class='archi'><h4>{e(nom)}</h4><div style='color:#1B5FC1;font-size:.85rem;font-weight:600'>{e(sous)}</div>"
             f"<p>{e(ROLES[s])}</p>{theme.pastille(detail[s], 'on' if actif[s] else 'demo')}</div>")

theme.titre_bloc("Parcours d'une recherche", "Dans l'ordre, ce qui se passe quand on lance un matching.")
html("<div class='lien'>"
     "<div class='noeud bout'>Offre<small>texte du poste</small></div><span class='fleche'>→</span>"
     "<div class='noeud'>Redis<small>résultat déjà connu ?</small></div><span class='fleche'>→</span>"
     "<div class='noeud'>ChromaDB<small>5 CV les plus proches</small></div><span class='fleche'>→</span>"
     "<div class='noeud'>MongoDB<small>fiches complètes</small></div><span class='fleche'>→</span>"
     "<div class='noeud'>Neo4j<small>contacts dans l'entreprise</small></div><span class='fleche'>→</span>"
     "<div class='noeud bout'>Top 5<small>classé et expliqué</small></div></div>")

# --- Mesure du gain du cache -------------------------------------------------
theme.titre_bloc("Mesurer le gain du cache",
                 "Le test lance chaque recherche deux fois : à froid (cache vidé), puis à chaud.")
a, b = st.columns([1, 3], vertical_alignment="bottom")
n = a.number_input("Nombre d'offres testées", 3, 20, 8)
if b.button("Lancer la mesure", type="primary"):
    with st.spinner("Mesure en cours… la première recherche charge le modèle si besoin."):
        st.session_state["bench"] = services.benchmark(int(n))
bench = st.session_state.get("bench")
if bench:
    miss, hit = bench["miss"], bench["hit"]
    # La toute première recherche inclut parfois le chargement du modèle : on l'écarte de la moyenne.
    m_miss = sum(miss[1:]) / max(len(miss) - 1, 1) if len(miss) > 2 else sum(miss) / len(miss)
    m_hit = sum(hit) / len(hit)
    k1, k2, k3 = st.columns(3)
    with k1:
        theme.kpi(f"{m_miss:.1f} ms", "Sans cache", "moyenne à froid")
    with k2:
        theme.kpi(f"{m_hit:.1f} ms", "Avec cache", "moyenne à chaud")
    with k3:
        theme.kpi(f"× {m_miss / max(m_hit, 0.001):.0f}", "Plus rapide", "grâce à Redis")
    etiquettes = [f"{(services.offre_par_id(i) or {}).get('titre', i)[:22]}" for i in bench["ids"]]
    fig = go.Figure()
    fig.add_bar(x=etiquettes, y=miss, name="Sans cache", marker_color=SAFRAN)
    fig.add_bar(x=etiquettes, y=hit, name="Avec cache", marker_color=COBALT)
    fig.update_layout(barmode="group", bargap=0.3)
    fig.update_yaxes(type="log", title="Temps de réponse (échelle logarithmique)",
                     tickvals=[0.1, 1, 10, 100, 1000, 10000], ticktext=["0,1 ms", "1 ms", "10 ms", "100 ms", "1 s", "10 s"])
    theme.style_graphique(fig, 380)
    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    st.caption("Mesure réalisée sur " + ("les vraies bases." if all(actif.values()) else
               "un mélange de vraies bases et de mode démo : les écarts réels dépendent des bases connectées."))

# --- État du cache et offres populaires --------------------------------------
stats, src_stats = services.stats_cache()
pop, src_pop = services.populaires(6)
g, dr = st.columns([1, 2], gap="large")
with g:
    theme.titre_bloc("État du cache")
    theme.kpi(stats["cles_en_cache"], "Recherches en mémoire", f"Mémoire utilisée : {stats['memoire_utilisee']}")
    st.write("")
    if st.button("Vider le cache"):
        vides, _ = services.vider_cache()
        st.toast(f"{vides} résultat(s) supprimé(s) du cache.")
        st.rerun()
with dr:
    theme.titre_bloc("Offres les plus recherchées", "Classement tenu à jour par Redis à chaque recherche.")
    if not pop:
        st.info("Aucune recherche pour l'instant. Lancez un matching pour alimenter ce classement.")
    else:
        lib = {i: (services.offre_par_id(i) or {}).get("titre", i) for i, _ in pop}
        fig = go.Figure(go.Bar(y=[f"{lib[i]} ({i[-4:]})" for i, _ in pop], x=[v for _, v in pop], orientation="h",
                               marker_color=COBALT))
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(title="Recherches", dtick=1)
        theme.style_graphique(fig, 300)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
