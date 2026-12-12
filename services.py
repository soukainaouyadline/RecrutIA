# -*- coding: utf-8 -*-
"""
services.py - Pont entre l'interface Streamlit et les 4 bases de données.

Chaque service (MongoDB, ChromaDB, Redis, Neo4j) est utilisé s'il répond ;
sinon l'interface bascule automatiquement sur modules/demo_backend.py pour ce
service précis. L'interface fonctionne donc avec Docker allumé, éteint, ou à moitié.

Toutes les fonctions publiques retournent des données prêtes à afficher.
"""

import os
import random
import time

import pandas as pd
import streamlit as st

os.environ.setdefault("MONGO_TIMEOUT_MS", "800")

SERVICES = ("mongo", "chroma", "redis", "neo4j")
LIBELLES = {
    "mongo": ("MongoDB", "Documents : CV et offres"),
    "chroma": ("ChromaDB", "Recherche sémantique"),
    "redis": ("Redis", "Cache des résultats"),
    "neo4j": ("Neo4j", "Réseau professionnel"),
}


# ----------------------------------------------------------------------
# État des services
# ----------------------------------------------------------------------
@st.cache_resource(show_spinner=False)
def _demo():
    from modules.demo_backend import DemoBackend
    return DemoBackend()


@st.cache_data(ttl=30, show_spinner=False)
def _sonder():
    """Teste chaque service. Retourne {service: (ok, détail)}."""
    res = {}
    try:
        from modules import db_mongo
        db_mongo.connect_mongo()
        n = db_mongo.count_cvs()
        res["mongo"] = (n > 0, f"{n} CV en base" if n else "Base vide : lancez seed_db.py")
    except Exception as e:
        res["mongo"] = (False, "Injoignable")
    try:
        import chromadb  # on n'importe pas vector_search ici : il charge le modèle d'embeddings (lent)
        client = chromadb.HttpClient(host="localhost", port=8000)
        n = client.get_collection("cvs").count()
        res["chroma"] = (n > 0, f"{n} vecteurs" if n else "Collection vide")
    except Exception:
        res["chroma"] = (False, "Injoignable ou non indexé")
    try:
        from modules import cache_redis
        cache_redis.redis_client.ping()
        res["redis"] = (True, "Connecté")
    except Exception:
        res["redis"] = (False, "Injoignable")
    try:
        from modules import graph_neo4j
        graph_neo4j.get_driver()
        res["neo4j"] = (True, "Connecté")
    except Exception:
        res["neo4j"] = (False, "Injoignable")
    return res


def etat():
    """{service: True/False} -> True si la vraie base est utilisée."""
    force = st.session_state.get("mode_demo", False)
    sonde = _sonder()
    return {s: bool(sonde[s][0]) and not force for s in SERVICES}


def details_etat():
    sonde = _sonder()
    force = st.session_state.get("mode_demo", False)
    return {s: ("Mode démo forcé" if force else sonde[s][1]) for s in SERVICES}


def _appel(service, reel, demo):
    """Appelle la vraie base ; si elle échoue, bascule sur le mode démo.
    Retourne (résultat, source) avec source = nom du service ou 'Démo'."""
    if etat()[service]:
        try:
            return reel(), LIBELLES[service][0]
        except Exception:
            pass
    return demo(), "Démo"


# ----------------------------------------------------------------------
# Données (CV et offres)
# ----------------------------------------------------------------------
def _version():
    return st.session_state.setdefault("v_donnees", 0)


@st.cache_resource(ttl=300, show_spinner="Chargement des données…")
def _charger(live_mongo, version):
    if live_mongo:
        try:
            from modules import db_mongo
            return db_mongo.get_all_cvs(), db_mongo.get_all_offres(), "MongoDB"
        except Exception:
            pass
    d = _demo()
    return d.get_all_cvs(), d.get_all_offres(), "Démo"


@st.cache_resource(ttl=300, show_spinner=False)
def _tables(live_mongo, version):
    cvs, offres, source = _charger(live_mongo, version)
    df_cv = pd.DataFrame([{
        "id": c["_id"], "nom": c.get("nom"), "ville": c.get("ville"), "titre": c.get("titre"),
        "domaine": c.get("domaine"), "experience": c.get("annees_experience") or 0,
        "ecole": (c.get("formation") or {}).get("ecole"),
        "niveau": (c.get("formation") or {}).get("niveau"),
        "competences": c.get("competences") or [], "langues": c.get("langues") or [],
    } for c in cvs])
    df_of = pd.DataFrame([{
        "id": o["_id"], "titre": o.get("titre"), "entreprise": o.get("entreprise"),
        "ville": o.get("ville"), "domaine": o.get("domaine"), "contrat": o.get("contrat"),
        "experience_min": o.get("experience_min") or 0, "salaire_mad": o.get("salaire_mad"),
        "competences": o.get("competences_requises") or [],
    } for o in offres])
    return {"cvs": {c["_id"]: c for c in cvs}, "offres": {o["_id"]: o for o in offres},
            "df_cv": df_cv, "df_of": df_of, "source": source}


def donnees():
    """{'cvs': {id: doc}, 'offres': {id: doc}, 'df_cv', 'df_of', 'source'}"""
    return _tables(etat()["mongo"], _version())


def cv_par_id(cv_id):
    return donnees()["cvs"].get(cv_id)


def offre_par_id(offre_id):
    return donnees()["offres"].get(offre_id)


# ----------------------------------------------------------------------
# Matching : cache Redis -> ChromaDB -> MongoDB -> Neo4j
# ----------------------------------------------------------------------
def _ms(t0):
    return (time.perf_counter() - t0) * 1000


def rechercher(offre_id, k=5, utiliser_cache=True):
    """Top k des candidats pour une offre, avec le détail de chaque étape.

    Retourne {"offre", "resultats": [{"cv", "score", "contacts"}], "cache": "HIT"/"MISS",
              "ms": durée totale, "etapes": [{"etape", "service", "ms", "note"}]}
    """
    demo = _demo()
    offre = offre_par_id(offre_id)
    etapes = []
    t_total = time.perf_counter()

    # 1. Cache Redis
    brut, src = None, "Démo"
    t0 = time.perf_counter()
    if utiliser_cache:
        def reel():
            from modules import cache_redis
            return cache_redis.get_cached_top5(offre_id)
        brut, src = _appel("redis", reel, lambda: demo.cache_get(offre_id))
    hit = brut is not None
    etapes.append({"etape": "Cache des résultats", "service": src, "ms": _ms(t0),
                   "note": "HIT : résultat déjà en mémoire" if hit else "MISS : aucun résultat en mémoire"})

    # 2. Recherche vectorielle (seulement si MISS)
    if not hit:
        t0 = time.perf_counter()

        def reel():
            from modules import vector_search
            return vector_search.search_top5(offre, k)
        brut, src = _appel("chroma", reel, lambda: demo.search_top5(offre, k))
        etapes.append({"etape": "Recherche sémantique", "service": src, "ms": _ms(t0),
                       "note": f"{len(brut)} candidats les plus proches"})
        t0 = time.perf_counter()

        def reel():
            from modules import cache_redis
            cache_redis.set_cached_top5(offre_id, brut)
        _, src = _appel("redis", reel, lambda: demo.cache_set(offre_id, brut))
        etapes.append({"etape": "Mise en cache (10 min)", "service": src, "ms": _ms(t0), "note": "Résultat stocké"})

    ids = [b["id"] for b in brut]

    # 3. Fiches complètes MongoDB
    t0 = time.perf_counter()

    def reel():
        from modules import db_mongo
        return db_mongo.get_cvs_by_ids(ids)
    cvs, src = _appel("mongo", reel, lambda: demo.get_cvs_by_ids(ids))
    par_id = {c["_id"]: c for c in cvs}
    etapes.append({"etape": "Lecture des CV", "service": src, "ms": _ms(t0), "note": f"{len(cvs)} fiches"})

    # 4. Contacts dans l'entreprise (Neo4j)
    t0 = time.perf_counter()

    def reel():
        from modules import graph_neo4j
        return graph_neo4j.contacts_dans_entreprise(offre_id, ids)
    contacts, src = _appel("neo4j", reel, lambda: demo.contacts_dans_entreprise(offre_id, ids))
    etapes.append({"etape": "Contacts dans l'entreprise", "service": src, "ms": _ms(t0),
                   "note": f"{sum(1 for v in contacts.values() if v)} candidat(s) bien relié(s)"})

    # 5. Popularité (Redis)
    def reel():
        from modules import cache_redis
        cache_redis.enregistrer_consultation_offre(offre_id)
    _appel("redis", reel, lambda: demo.enregistrer_consultation(offre_id))

    resultats = [{"cv": par_id[b["id"]], "score": b["score"], "contacts": contacts.get(b["id"], 0)}
                 for b in brut if b["id"] in par_id]
    return {"offre": offre, "resultats": resultats, "cache": "HIT" if hit else "MISS",
            "ms": _ms(t_total), "etapes": etapes}


# ----------------------------------------------------------------------
# Réseau (Neo4j)
# ----------------------------------------------------------------------
def cooptation(offre_id, limite=10, meme_domaine=True):
    def reel():
        from modules import graph_neo4j
        return graph_neo4j.cooptation(offre_id, limite, meme_domaine)
    return _appel("neo4j", reel, lambda: _demo().cooptation(offre_id, limite, meme_domaine))


def contacts(cv_id):
    def reel():
        from modules import graph_neo4j
        return graph_neo4j.contacts(cv_id)
    return _appel("neo4j", reel, lambda: _demo().contacts(cv_id))


def chemin(cv_a, cv_b, max_degres=6):
    def reel():
        from modules import graph_neo4j
        return graph_neo4j.chemin(cv_a, cv_b, max_degres)
    return _appel("neo4j", reel, lambda: _demo().chemin(cv_a, cv_b, max_degres))


def stats_reseau():
    def reel():
        from modules import graph_neo4j
        return {"noeuds": graph_neo4j.compter_noeuds(), "relations": graph_neo4j.compter_relations()}
    d = _demo()
    return _appel("neo4j", reel, lambda: {"noeuds": d.compter_noeuds(), "relations": d.compter_relations()})


# ----------------------------------------------------------------------
# Cache et performances (Redis)
# ----------------------------------------------------------------------
def stats_cache():
    def reel():
        from modules import cache_redis
        return cache_redis.get_cache_stats()
    return _appel("redis", reel, lambda: _demo().cache_stats())


def populaires(n=5):
    def reel():
        from modules import cache_redis
        return cache_redis.get_offres_populaires(n)
    return _appel("redis", reel, lambda: _demo().populaires(n))


def vider_cache():
    def reel():
        from modules import cache_redis
        return cache_redis.invalidate_all_cache()
    return _appel("redis", reel, lambda: _demo().cache_invalidate())


def benchmark(n=8, seed=None):
    """Mesure n recherches sans cache (MISS) puis avec cache (HIT) sur les mêmes offres."""
    rng = random.Random(seed)
    ids = rng.sample(list(donnees()["offres"]), n)
    vider_cache()
    miss = [rechercher(i)["ms"] for i in ids]
    hit = [rechercher(i)["ms"] for i in ids]
    return {"ids": ids, "miss": miss, "hit": hit}


# ----------------------------------------------------------------------
# Publication : écrit dans les 4 bases
# ----------------------------------------------------------------------
def _prochain_id(prefixe, existants):
    nums = [int(i.split("_")[1]) for i in existants if i.startswith(prefixe + "_") and i.split("_")[1].isdigit()]
    return f"{prefixe}_{(max(nums) if nums else 0) + 1:04d}"


def _etape(nom, service, fonction_reelle, fonction_demo):
    t0 = time.perf_counter()
    try:
        _, src = _appel(service, fonction_reelle, fonction_demo)
        return {"etape": nom, "service": src, "ok": True, "ms": _ms(t0), "erreur": ""}
    except Exception as e:
        return {"etape": nom, "service": LIBELLES[service][0], "ok": False, "ms": _ms(t0), "erreur": str(e)}


def _rafraichir():
    _charger.clear()
    _tables.clear()
    st.session_state["v_donnees"] = _version() + 1


def publier_cv(nom, titre, domaine, ville, experience, ecole, niveau, competences, langues):
    demo = _demo()
    cv_id = _prochain_id("cv", donnees()["cvs"])
    resume = (f"{titre} avec {experience} an(s) d'expérience, basé(e) à {ville}. "
              f"Diplômé(e) de {ecole} ({niveau}). Compétences : {', '.join(competences)}.")
    cv = {"_id": cv_id, "nom": nom, "ville": ville, "titre": titre, "domaine": domaine,
          "competences": competences, "annees_experience": experience,
          "formation": {"ecole": ecole, "niveau": niveau}, "langues": langues,
          "experiences": [], "resume": resume}

    def mongo():
        from modules import db_mongo
        db_mongo.insert_cv(cv)

    def chroma():
        from modules import vector_search
        from modules import db_mongo
        document = db_mongo.get_cv_by_id(cv_id)
        if document is None:
            raise ValueError("CV absent de MongoDB")
        vector_search.index_cv(document)

    def neo():
        from modules import graph_neo4j
        graph_neo4j.ajouter_candidat(cv)

    def redis_():
        from modules import cache_redis
        cache_redis.invalidate_all_cache()

    # En mode démo, l'insertion en mémoire est faite par l'étape « document » (elle ajoute aussi
    # le candidat au réseau) ; les autres étapes n'ont rien à écrire.
    etapes = [_etape("Document enregistré", "mongo", mongo, lambda: demo.ajouter_cv(cv)),
              _etape("Profil indexé pour la recherche", "chroma", chroma, lambda: None),
              _etape("Ajouté au réseau", "neo4j", neo, lambda: None),
              _etape("Cache invalidé", "redis", redis_, demo.cache_invalidate)]
    _rafraichir()
    return cv_id, etapes


def publier_offre(titre, entreprise, domaine, ville, contrat, experience_min, salaire, competences):
    demo = _demo()
    offre_id = _prochain_id("offre", donnees()["offres"])
    description = (f"{entreprise} recrute un(e) {titre} ({contrat}) à {ville}. "
                   f"Profil recherché : {experience_min} an(s) d'expérience minimum, "
                   f"maîtrise de {', '.join(competences)}.")
    offre = {"_id": offre_id, "titre": titre, "entreprise": entreprise, "ville": ville,
             "domaine": domaine, "contrat": contrat, "competences_requises": competences,
             "experience_min": experience_min, "salaire_mad": salaire or None,
             "description": description}

    def mongo():
        from modules import db_mongo
        db_mongo.insert_offre(offre)

    def chroma():
        from modules import vector_search
        from modules import db_mongo
        document = db_mongo.get_offre_by_id(offre_id)
        if document is None:
            raise ValueError("Offre absente de MongoDB")
        vector_search.index_offre(document)

    def neo():
        from modules import graph_neo4j
        graph_neo4j.ajouter_offre(offre)

    etapes = [_etape("Document enregistré", "mongo", mongo, lambda: demo.ajouter_offre(offre)),
              _etape("Offre indexée pour la recherche", "chroma", chroma, lambda: None),
              _etape("Ajoutée au réseau", "neo4j", neo, lambda: None)]
    _rafraichir()
    return offre_id, etapes
