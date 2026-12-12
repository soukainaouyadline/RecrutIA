# -*- coding: utf-8 -*-
import streamlit as st

import services
from ui import theme
from ui.theme import chips, e, html

d = services.donnees()
df_cv, df_of = d["df_cv"], d["df_of"]

theme.titre_page("Explorer les candidats et les offres",
                 "Filtrez par domaine, ville, compétences ou expérience, puis ouvrez une fiche.")


def contient_toutes(listes, voulues):
    voulues = set(voulues)
    return listes.apply(lambda l: voulues.issubset(set(l)))


onglet_cv, onglet_of = st.tabs([f"Candidats ({len(df_cv):,})".replace(",", "\u202f"),
                                f"Offres ({len(df_of):,})".replace(",", "\u202f")])

# --- Candidats ---------------------------------------------------------------
with onglet_cv:
    a, b, c = st.columns([1.3, 1, 1])
    q = a.text_input("Nom ou titre", key="e_cv_q", placeholder="Ex. Data Engineer, Rabat…")
    domaines = b.multiselect("Domaine", sorted(df_cv["domaine"].dropna().unique()), key="e_cv_d", placeholder="Tous")
    villes = c.multiselect("Ville", sorted(df_cv["ville"].dropna().unique()), key="e_cv_v", placeholder="Tous")
    a, b = st.columns([2, 1])
    toutes = sorted(df_cv["competences"].explode().dropna().unique())
    comp = a.multiselect("Compétences (le candidat les a toutes)", toutes, key="e_cv_c", placeholder="Tous")
    exp_max = int(df_cv["experience"].max())
    exp = b.slider("Années d'expérience", 0, exp_max, (0, exp_max), key="e_cv_e")

    f = df_cv
    if q:
        masque = f["nom"].str.contains(q, case=False, na=False) | f["titre"].str.contains(q, case=False, na=False)
        f = f[masque]
    if domaines:
        f = f[f["domaine"].isin(domaines)]
    if villes:
        f = f[f["ville"].isin(villes)]
    if comp:
        f = f[contient_toutes(f["competences"], comp)]
    f = f[f["experience"].between(*exp)]

    st.markdown(f"**{len(f):,}** candidat(s) correspondent".replace(",", "\u202f"))
    table = f.assign(competences=f["competences"].map(", ".join))[
        ["nom", "titre", "ville", "domaine", "experience", "ecole", "niveau", "competences"]]
    ev = st.dataframe(table, use_container_width=True, hide_index=True, height=340, on_select="rerun",
                      selection_mode="single-row", key="e_cv_table",
                      column_config={"nom": "Nom", "titre": "Titre", "ville": "Ville", "domaine": "Domaine",
                                     "experience": st.column_config.NumberColumn("Expérience (ans)", format="%d"),
                                     "ecole": "École", "niveau": "Niveau", "competences": "Compétences"})
    lignes = ev.selection.rows if ev and ev.selection else []
    if lignes and len(f):
        cv = services.cv_par_id(f.iloc[lignes[0]]["id"])
        html(f"<div class='carte'><div style='font-family:Bricolage Grotesque,sans-serif;font-weight:700;"
             f"font-size:1.35rem'>{e(cv['nom'])}</div><div style='color:#4A5F73;margin-bottom:.7rem'>"
             f"{e(cv['titre'])} · {e(cv['ville'])} · {e(cv.get('annees_experience', 0))} an(s) d'expérience</div>"
             f"{chips(cv.get('competences') or [], 'ok')}"
             f"<p style='margin:.7rem 0 .2rem'>{e(cv.get('resume', ''))}</p>"
             f"<div style='color:#4A5F73;font-size:.9rem'>Langues : {e(', '.join(cv.get('langues') or []) or 'Non renseignées')}"
             f"</div></div>")
    else:
        st.caption("Cliquez sur une ligne pour ouvrir la fiche du candidat.")

# --- Offres ------------------------------------------------------------------
with onglet_of:
    a, b, c, d_ = st.columns([1.3, 1, 1, 1])
    q = a.text_input("Poste ou entreprise", key="e_of_q", placeholder="Ex. Développeur, Atos…")
    domaines = b.multiselect("Domaine", sorted(df_of["domaine"].dropna().unique()), key="e_of_d", placeholder="Tous")
    villes = c.multiselect("Ville", sorted(df_of["ville"].dropna().unique()), key="e_of_v", placeholder="Tous")
    contrats = d_.multiselect("Contrat", sorted(df_of["contrat"].dropna().unique()), key="e_of_t", placeholder="Tous")
    a, b = st.columns([2, 1])
    comp = a.multiselect("Compétences exigées (l'offre les demande toutes)",
                         sorted(df_of["competences"].explode().dropna().unique()), key="e_of_c")
    sal_min, sal_max = int(df_of["salaire_mad"].min()), int(df_of["salaire_mad"].max())
    sal = b.slider("Salaire (MAD / mois)", sal_min, sal_max, (sal_min, sal_max), step=500, key="e_of_s")

    f = df_of
    if q:
        masque = f["titre"].str.contains(q, case=False, na=False) | f["entreprise"].str.contains(q, case=False, na=False)
        f = f[masque]
    if domaines:
        f = f[f["domaine"].isin(domaines)]
    if villes:
        f = f[f["ville"].isin(villes)]
    if contrats:
        f = f[f["contrat"].isin(contrats)]
    if comp:
        f = f[contient_toutes(f["competences"], comp)]
    f = f[f["salaire_mad"].between(*sal) | (f["salaire_mad"].isna() & (sal == (sal_min, sal_max)))]

    st.markdown(f"**{len(f):,}** offre(s) correspondent".replace(",", "\u202f"))
    table = f.assign(competences=f["competences"].map(", ".join))[
        ["titre", "entreprise", "ville", "domaine", "contrat", "experience_min", "salaire_mad", "competences"]]
    ev = st.dataframe(table, use_container_width=True, hide_index=True, height=340, on_select="rerun",
                      selection_mode="single-row", key="e_of_table",
                      column_config={"titre": "Poste", "entreprise": "Entreprise", "ville": "Ville",
                                     "domaine": "Domaine", "contrat": "Contrat",
                                     "experience_min": st.column_config.NumberColumn("Expérience min.", format="%d an(s)"),
                                     "salaire_mad": st.column_config.NumberColumn("Salaire (MAD)", format="%d"),
                                     "competences": "Compétences"})
    lignes = ev.selection.rows if ev and ev.selection else []
    if lignes and len(f):
        oid = f.iloc[lignes[0]]["id"]
        o = services.offre_par_id(oid)
        html(f"<div class='offre'><h3>{e(o['titre'])}</h3><div class='meta'>{e(o['entreprise'])} · {e(o['ville'])} · "
             f"{e(o['contrat'])}</div>{chips(o.get('competences_requises') or [])}"
             f"<p style='margin:.8rem 0 0;color:#C9D6E3'>{e(o.get('description', ''))}</p></div>")
        if st.button("Voir les meilleurs profils pour cette offre", type="primary"):
            st.session_state["offre_id"] = oid
            st.switch_page("views/matching.py")
    else:
        st.caption("Cliquez sur une ligne pour ouvrir l'offre et lancer le matching.")
