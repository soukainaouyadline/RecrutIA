# -*- coding: utf-8 -*-
import streamlit as st

import services
from ui import theme
from ui.theme import e, html

d = services.donnees()
df_cv, df_of = d["df_cv"], d["df_of"]

theme.titre_page("Publier un CV ou une offre",
                 "Chaque publication est écrite dans les quatre bases : document, recherche sémantique, "
                 "réseau, et le cache est vidé pour que les prochains résultats tiennent compte du nouveau profil.")

villes = sorted(df_cv["ville"].dropna().unique())
domaines = sorted(df_cv["domaine"].dropna().unique())
competences = sorted(set(df_cv["competences"].explode().dropna()) | set(df_of["competences"].explode().dropna()))


def afficher_etapes(identifiant, etapes, libelle):
    if all(x["ok"] for x in etapes):
        st.success(f"{libelle} publié sous l'identifiant {identifiant}. Il est déjà utilisable dans le matching.")
    else:
        st.warning(f"{libelle} {identifiant} partiellement publié. Vérifiez les étapes en échec ci-dessous.")
    lignes = "".join(
        f"<div class='etape'><div style='{'' if x['ok'] else 'color:#C4455B'}'>{'✓' if x['ok'] else '✗'} {e(x['etape'])}"
        f"{'' if x['ok'] else '<br><span class=s>' + e(x['erreur']) + '</span>'}</div>"
        f"<div class='s'>{e(x['service'])}</div><div class='t'>{x['ms']:.0f} ms</div></div>" for x in etapes)
    html(f"<div class='carte'>{lignes}</div>")


onglet_cv, onglet_of = st.tabs(["Nouveau CV", "Nouvelle offre"])

with onglet_cv:
    with st.form("form_cv", clear_on_submit=False):
        a, b = st.columns(2)
        nom = a.text_input("Nom complet")
        titre = b.text_input("Titre du profil", placeholder="Ex. Data Engineer")
        a, b, c = st.columns(3)
        domaine = a.selectbox("Domaine", domaines, key="p_cv_dom")
        ville = b.selectbox("Ville", villes, key="p_cv_ville")
        experience = c.number_input("Années d'expérience", 0, 40, 0)
        a, b = st.columns(2)
        ecole = a.selectbox("École", sorted(df_cv["ecole"].dropna().unique()))
        niveau = b.selectbox("Niveau", sorted(df_cv["niveau"].dropna().unique()))
        comp = st.multiselect("Compétences", competences, key="p_cv_comp", placeholder="Choisir une ou plusieurs compétences")
        langues = st.multiselect("Langues", sorted(set(df_cv["langues"].explode().dropna())), default=["Arabe", "Français"])
        envoyer = st.form_submit_button("Publier le CV", type="primary")
    if envoyer:
        manque = [n for n, v in (("le nom", nom.strip()), ("le titre", titre.strip()), ("au moins une compétence", comp)) if not v]
        if manque:
            st.error("Il manque " + ", ".join(manque) + ".")
        else:
            with st.spinner("Écriture dans les quatre bases…"):
                cv_id, etapes = services.publier_cv(nom.strip(), titre.strip(), domaine, ville, int(experience),
                                                    ecole, niveau, comp, langues)
            afficher_etapes(cv_id, etapes, "CV")

with onglet_of:
    with st.form("form_offre", clear_on_submit=False):
        a, b = st.columns(2)
        titre = a.text_input("Intitulé du poste", placeholder="Ex. Ingénieur data")
        entreprise = b.text_input("Entreprise", placeholder="Ex. Atos Maroc")
        a, b, c = st.columns(3)
        domaine = a.selectbox("Domaine", domaines, key="p_of_dom")
        ville = b.selectbox("Ville", villes, key="p_of_ville")
        contrat = c.selectbox("Contrat", sorted(df_of["contrat"].dropna().unique()))
        a, b = st.columns(2)
        exp_min = a.number_input("Expérience minimum (ans)", 0, 30, 0)
        salaire = b.number_input("Salaire mensuel en MAD (0 = non précisé)", 0, 200000, 0, step=500)
        comp = st.multiselect("Compétences demandées", competences, key="p_of_comp", placeholder="Choisir une ou plusieurs compétences")
        envoyer = st.form_submit_button("Publier l'offre", type="primary")
    if envoyer:
        manque = [n for n, v in (("l'intitulé", titre.strip()), ("l'entreprise", entreprise.strip()), ("au moins une compétence", comp)) if not v]
        if manque:
            st.error("Il manque " + ", ".join(manque) + ".")
        else:
            with st.spinner("Écriture dans les quatre bases…"):
                offre_id, etapes = services.publier_offre(titre.strip(), entreprise.strip(), domaine, ville, contrat,
                                                          int(exp_min), int(salaire), comp)
            afficher_etapes(offre_id, etapes, "Offre")
