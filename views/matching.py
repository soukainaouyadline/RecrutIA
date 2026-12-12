# -*- coding: utf-8 -*-
import streamlit as st

import services
from ui import theme
from ui.theme import anneau, chips, e, html

d = services.donnees()
df_of = d["df_of"]

theme.titre_page("Les cinq meilleurs profils pour chaque offre",
                 "Sélectionnez une offre. Les candidats sont classés par proximité avec le poste, "
                 "puis on regarde qui connaît quelqu'un dans l'entreprise.")

# Arrivée depuis le tableau de bord : on pré-sélectionne l'offre et on remet les filtres à zéro
if "offre_id" in st.session_state:
    st.session_state["m_offre"] = st.session_state.pop("offre_id")
    st.session_state["m_domaine"], st.session_state["m_ville"] = "Tous", "Toutes"

f1, f2, f3 = st.columns([1.1, 1, 2.4])
domaine = f1.selectbox("Domaine", ["Tous"] + sorted(df_of["domaine"].dropna().unique()), key="m_domaine")
ville = f2.selectbox("Ville", ["Toutes"] + sorted(df_of["ville"].dropna().unique()), key="m_ville")
sub = df_of
if domaine != "Tous":
    sub = sub[sub["domaine"] == domaine]
if ville != "Toutes":
    sub = sub[sub["ville"] == ville]
if sub.empty:
    st.warning("Aucune offre pour ces filtres. Élargissez le domaine ou la ville.")
    st.stop()
libelles = {r.id: f"{r.titre} · {r.entreprise} · {r.ville}" for r in sub.itertuples()}
if st.session_state.get("m_offre") not in libelles:
    st.session_state.pop("m_offre", None)
offre_id = f3.selectbox("Offre", list(libelles), format_func=libelles.get, key="m_offre")
offre = services.offre_par_id(offre_id)
requises = offre.get("competences_requises") or []

# --- Fiche de l'offre --------------------------------------------------------
gauche, droite = st.columns([3, 1.1], gap="large")
with gauche:
    salaire = offre.get("salaire_mad")
    sal = f"<div class='sal'>{int(salaire):,} MAD / mois</div>".replace(",", "\u202f") if salaire else ""
    html(f"<div class='offre'><h3>{e(offre['titre'])}</h3>"
         f"<div class='meta'>{e(offre['entreprise'])} · {e(offre['ville'])} · {e(offre['domaine'])} · "
         f"{e(offre['contrat'])} · {e(offre.get('experience_min', 0))} an(s) d'expérience minimum</div>"
         f"{chips(requises)}<div style='margin-top:.6rem'>{sal}</div></div>")
with droite:
    st.write("")
    utiliser_cache = st.toggle("Utiliser le cache", value=True,
                               help="Désactivé, la recherche est refaite à chaque clic.")
    lancer = st.button("Trouver les 5 meilleurs profils", type="primary", use_container_width=True)

if lancer:
    with st.spinner("Comparaison des profils…"):
        st.session_state["m_resultat"] = services.rechercher(offre_id, 5, utiliser_cache)

res = st.session_state.get("m_resultat")
if not res or res["offre"]["_id"] != offre_id:
    st.info("Cliquez sur « Trouver les 5 meilleurs profils » pour lancer la recherche.")
    st.stop()

# --- Résumé de la recherche --------------------------------------------------
badge = ("<span class='badge hit'>Résultat issu du cache</span>" if res["cache"] == "HIT"
         else "<span class='badge miss'>Calculé à l'instant</span>")
sources = sorted({s["service"] for s in res["etapes"]})
st.write("")
html(f"{badge} &nbsp;<b style='font-size:1.1rem'>{res['ms']:.1f} ms</b> "
     f"<span style='color:#4A5F73'>&nbsp;·&nbsp; sources : {e(', '.join(sources))}</span>")
if res["cache"] == "MISS":
    st.caption("Relancez la même recherche : le résultat viendra du cache, bien plus vite.")

# --- Candidats ---------------------------------------------------------------
for rang, r in enumerate(res["resultats"], start=1):
    cv = r["cv"]
    competences = cv.get("competences") or []
    communes = [s for s in requises if s in competences]
    manquantes = [s for s in requises if s not in competences]
    autres = [s for s in competences if s not in requises][:4]
    exp = cv.get("annees_experience") or 0
    exp_min = offre.get("experience_min") or 0
    exp_ok = "color:#1E8F6B" if exp >= exp_min else "color:#C4455B"
    niveau = (cv.get("formation") or {}).get("niveau", "")
    if r["contacts"]:
        reseau = (f"<span class='badge reseau'>{r['contacts']} contact{'s' if r['contacts'] > 1 else ''} "
                  f"chez {e(offre['entreprise'])}</span>")
    else:
        reseau = "<span style='color:#4A5F73;font-size:.85rem'>Aucun contact connu dans l'entreprise</span>"
    html(f"<div class='cand {'premier' if rang == 1 else ''}'>"
         f"<div class='rang'>{rang}</div><div>{anneau(r['score'])}</div>"
         f"<div><div class='nom'>{e(cv['nom'])}</div>"
         f"<div class='sous'>{e(cv['titre'])} · {e(cv['ville'])} · {e(niveau)}</div>"
         f"{chips(communes, 'ok')}{chips(manquantes, 'manque')}{chips(autres, 'neutre')}</div>"
         f"<div class='droite'>{reseau}<div class='exp' style='{exp_ok}'>{exp} an(s) d'expérience</div>"
         f"<div class='exp'>{len(communes)} sur {len(requises)} compétences</div></div></div>")
    with st.expander(f"Voir le CV de {cv['nom']}"):
        st.write(cv.get("resume", ""))
        a, b = st.columns(2)
        a.markdown("**Langues**  \n" + (", ".join(cv.get("langues") or []) or "Non renseignées"))
        b.markdown("**Formation**  \n" + f"{(cv.get('formation') or {}).get('ecole', '')} · {niveau}")
        if cv.get("experiences"):
            st.markdown("**Expériences**")
            for x in cv["experiences"]:
                st.markdown(f"- {x.get('poste')} chez {x.get('entreprise')} ({x.get('duree_mois')} mois)")

st.caption("Légende : compétences en bleu plein = demandées et maîtrisées, en pointillés rouges = demandées "
           "mais absentes, en gris-bleu = autres compétences du candidat.")

# --- Détail technique --------------------------------------------------------
with st.expander("Comment ce résultat a été obtenu"):
    lignes = "".join(
        f"<div class='etape'><div>{e(s['etape'])}<br><span class='s'>{e(s['note'])}</span></div>"
        f"<div class='s'>{e(s['service'])}</div><div class='t'>{s['ms']:.1f} ms</div></div>"
        for s in res["etapes"])
    html(f"<div>{lignes}</div>")
    st.caption("Le score est une similarité entre le texte de l'offre et celui du CV (0 à 100). "
               "En mode démo, il combine un score de texte et la couverture des compétences demandées.")
