# -*- coding: utf-8 -*-
"""
modules/graph_neo4j.py - Couche Neo4j de la Plateforme de Recrutement.

Réseau professionnel sous forme de graphe :

    Noeuds    : Candidat, Offre, Entreprise, Ecole, Competence, Ville
    Relations : (Candidat)-[:HABITE_A]->(Ville)
                (Candidat)-[:A_ETUDIE_A]->(Ecole)
                (Candidat)-[:MAITRISE]->(Competence)
                (Candidat)-[:A_TRAVAILLE_CHEZ]->(Entreprise)
                (Candidat)-[:CONNAIT]-(Candidat)          <- réseau généré
                (Offre)-[:PUBLIEE_PAR]->(Entreprise)
                (Offre)-[:SITUEE_A]->(Ville)
                (Offre)-[:REQUIERT]->(Competence)

Les identifiants (cv_0001, offre_0001) sont les mêmes que dans MongoDB,
ChromaDB et Redis.

Configuration (variables d'environnement, toutes optionnelles) :
    NEO4J_ENV       "local" (défaut) ou "docker"
    NEO4J_URI       URI complète ; prioritaire sur NEO4J_ENV
    NEO4J_USER      défaut : neo4j
    NEO4J_PASSWORD  défaut : password123   (doit correspondre à docker-compose.yml)

Exemple pour les autres modules :
    from modules.graph_neo4j import charger_graphe, cooptation, contacts, chemin
"""

import logging
import os
import random
from collections import defaultdict

from neo4j import GraphDatabase
from neo4j.exceptions import Neo4jError, ServiceUnavailable, AuthError

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
URI_PAR_ENV = {
    "local": "bolt://localhost:7687",
    "docker": "bolt://neo4j:7687",      # nom du service dans docker-compose
}
TAILLE_LOT = 500          # noeuds envoyés par requête (UNWIND)
TAILLE_LOT_LIENS = 1000   # relations CONNAIT envoyées par requête
CONTACTS_MIN, CONTACTS_MAX = 2, 6   # contacts choisis par candidat
PART_PROCHES = 0.8                  # 80 % école/entreprise commune, 20 % au hasard

# Une contrainte d'unicité par type de noeud (crée aussi un index)
CONTRAINTES = [("Candidat", "id"), ("Offre", "id"), ("Entreprise", "nom"),
               ("Ecole", "nom"), ("Competence", "nom"), ("Ville", "nom")]

_driver = None


# --------------------------------------------------------------------------
# Exceptions
# --------------------------------------------------------------------------
class Neo4jConnectionError(Exception):
    """Neo4j est injoignable ou les identifiants sont faux."""


# --------------------------------------------------------------------------
# Connexion
# --------------------------------------------------------------------------
def get_neo4j_uri():
    uri = os.getenv("NEO4J_URI")
    if uri:
        return uri
    env = os.getenv("NEO4J_ENV", "local").strip().lower()
    if env not in URI_PAR_ENV:
        raise Neo4jConnectionError(f"NEO4J_ENV='{env}' invalide. Valeurs possibles : {list(URI_PAR_ENV)}")
    return URI_PAR_ENV[env]


def get_driver():
    """Retourne le driver Neo4j (créé une seule fois, puis réutilisé)."""
    global _driver
    if _driver is not None:
        return _driver
    uri = get_neo4j_uri()
    auth = (os.getenv("NEO4J_USER", "neo4j"), os.getenv("NEO4J_PASSWORD", "password123"))
    try:
        driver = GraphDatabase.driver(uri, auth=auth)
        driver.verify_connectivity()
    except AuthError as e:
        raise Neo4jConnectionError("Identifiants Neo4j refusés (voir NEO4J_AUTH dans docker-compose.yml)") from e
    except (ServiceUnavailable, OSError) as e:
        raise Neo4jConnectionError(f"Impossible de joindre Neo4j sur {uri}. Le conteneur est-il démarré ?") from e
    _driver = driver
    logger.info("Connecté à Neo4j (%s)", uri)
    return _driver


def close_driver():
    global _driver
    if _driver is not None:
        _driver.close()
    _driver = None


def _executer(cypher, **params):
    """Exécute une requête Cypher et retourne la liste des lignes (dict)."""
    with get_driver().session() as s:
        return s.run(cypher, **params).data()


def _lots(liste, taille):
    for i in range(0, len(liste), taille):
        yield liste[i:i + taille]


# --------------------------------------------------------------------------
# Préparation des données (MongoDB / dataset.json -> format du graphe)
# --------------------------------------------------------------------------
def _nettoyer_liste(valeurs):
    """Garde les valeurs non vides, sans doublon, dans l'ordre."""
    return list(dict.fromkeys(v for v in (valeurs or []) if v))


def _preparer_cv(cv):
    """Document CV -> dictionnaire simple pour Neo4j (les valeurs vides deviennent None)."""
    formation = cv.get("formation") or {}
    return {
        "id": cv.get("_id") or cv.get("id"),
        "nom": cv.get("nom"),
        "titre": cv.get("titre"),
        "domaine": cv.get("domaine"),
        "experience": cv.get("annees_experience"),
        "ville": cv.get("ville") or None,
        "ecole": formation.get("ecole") or None,
        "competences": _nettoyer_liste(cv.get("competences")),
        "entreprises": _nettoyer_liste(e.get("entreprise") for e in (cv.get("experiences") or [])),
    }


def _preparer_offre(offre):
    return {
        "id": offre.get("_id") or offre.get("id"),
        "titre": offre.get("titre"),
        "contrat": offre.get("contrat"),
        "domaine": offre.get("domaine"),
        "entreprise": offre.get("entreprise") or None,
        "ville": offre.get("ville") or None,
        "competences": _nettoyer_liste(offre.get("competences_requises") or offre.get("competences")),
    }


# Requêtes d'écriture (UNWIND = une requête pour tout un lot).
# CASE WHEN x IS NULL THEN [] ELSE [x] END : on ne crée pas de noeud pour une valeur vide
# (Neo4j refuse un MERGE sur une propriété null).
CYPHER_CANDIDATS = """
UNWIND $lot AS c
MERGE (p:Candidat {id: c.id})
  SET p.nom = c.nom, p.titre = c.titre, p.domaine = c.domaine, p.experience = c.experience
FOREACH (v IN CASE WHEN c.ville IS NULL THEN [] ELSE [c.ville] END |
    MERGE (x:Ville {nom: v}) MERGE (p)-[:HABITE_A]->(x))
FOREACH (e IN CASE WHEN c.ecole IS NULL THEN [] ELSE [c.ecole] END |
    MERGE (x:Ecole {nom: e}) MERGE (p)-[:A_ETUDIE_A]->(x))
FOREACH (comp IN c.competences |
    MERGE (k:Competence {nom: comp}) MERGE (p)-[:MAITRISE]->(k))
FOREACH (ent IN c.entreprises |
    MERGE (x:Entreprise {nom: ent}) MERGE (p)-[:A_TRAVAILLE_CHEZ]->(x))
"""

CYPHER_OFFRES = """
UNWIND $lot AS o
MERGE (f:Offre {id: o.id})
  SET f.titre = o.titre, f.contrat = o.contrat, f.domaine = o.domaine
FOREACH (e IN CASE WHEN o.entreprise IS NULL THEN [] ELSE [o.entreprise] END |
    MERGE (x:Entreprise {nom: e}) MERGE (f)-[:PUBLIEE_PAR]->(x))
FOREACH (v IN CASE WHEN o.ville IS NULL THEN [] ELSE [o.ville] END |
    MERGE (x:Ville {nom: v}) MERGE (f)-[:SITUEE_A]->(x))
FOREACH (comp IN o.competences |
    MERGE (k:Competence {nom: comp}) MERGE (f)-[:REQUIERT]->(k))
"""

CYPHER_CONNAIT = """
UNWIND $lot AS l
MATCH (a:Candidat {id: l.a}), (b:Candidat {id: l.b})
MERGE (a)-[:CONNAIT]->(b)
"""


# --------------------------------------------------------------------------
# Chargement initial (appelé par seed_db.py)
# --------------------------------------------------------------------------
def reset():
    """Vide entièrement le graphe (noeuds + relations)."""
    _executer("MATCH (n) DETACH DELETE n")


def creer_contraintes():
    for label, prop in CONTRAINTES:
        _executer(f"CREATE CONSTRAINT IF NOT EXISTS FOR (n:{label}) REQUIRE n.{prop} IS UNIQUE")


def generer_reseau(donnees_cv, seed=42):
    """Génère les paires CONNAIT (le dataset ne dit pas qui connaît qui).

    Chaque candidat choisit 2 à 6 contacts : 80 % parmi les anciens de son école
    ou les collègues de ses entreprises, 20 % au hasard (relie les groupes entre eux).
    Retourne un set de paires triées, sans doublon : {("cv_0001", "cv_0042"), ...}
    """
    rng = random.Random(seed)   # même seed -> même réseau pour toute l'équipe
    par_ecole, par_entreprise = defaultdict(list), defaultdict(list)
    for c in donnees_cv:
        if c["ecole"]:
            par_ecole[c["ecole"]].append(c["id"])
        for e in c["entreprises"]:
            par_entreprise[e].append(c["id"])

    tous = [c["id"] for c in donnees_cv]
    liens = set()
    for c in donnees_cv:
        proches = list(par_ecole.get(c["ecole"], []))
        for e in c["entreprises"]:
            proches += par_entreprise[e]
        for _ in range(rng.randint(CONTACTS_MIN, CONTACTS_MAX)):
            source = proches if proches and rng.random() < PART_PROCHES else tous
            autre = rng.choice(source)
            if autre != c["id"]:
                liens.add(tuple(sorted((c["id"], autre))))
    return liens


def charger_graphe(cvs=None, offres=None, vider=True, seed=42):
    """Construit tout le graphe.

    cvs, offres : listes de documents (format MongoDB / dataset.json).
                  Si None, ils sont lus dans MongoDB via modules.db_mongo.
    vider       : True -> le graphe est vidé avant (réexécutable sans doublon).
    Retourne un bilan : {"candidats", "offres", "connait", "noeuds_par_type"}.
    """
    if cvs is None or offres is None:
        from modules import db_mongo
        cvs = db_mongo.get_all_cvs() if cvs is None else cvs
        offres = db_mongo.get_all_offres() if offres is None else offres

    if vider:
        reset()
    creer_contraintes()

    donnees_cv = [d for d in map(_preparer_cv, cvs) if d["id"]]
    donnees_offres = [d for d in map(_preparer_offre, offres) if d["id"]]

    for lot in _lots(donnees_cv, TAILLE_LOT):
        _executer(CYPHER_CANDIDATS, lot=lot)
    logger.info("%d candidats créés", len(donnees_cv))

    for lot in _lots(donnees_offres, TAILLE_LOT):
        _executer(CYPHER_OFFRES, lot=lot)
    logger.info("%d offres créées", len(donnees_offres))

    liens = generer_reseau(donnees_cv, seed)
    for lot in _lots([{"a": a, "b": b} for a, b in liens], TAILLE_LOT_LIENS):
        _executer(CYPHER_CONNAIT, lot=lot)
    logger.info("%d relations CONNAIT créées", len(liens))

    return {"candidats": len(donnees_cv), "offres": len(donnees_offres),
            "connait": len(liens), "noeuds_par_type": compter_noeuds()}


# --------------------------------------------------------------------------
# Mises à jour (appelées par app.py quand on publie / supprime)
# --------------------------------------------------------------------------
def ajouter_candidat(cv):
    """Ajoute (ou met à jour) un candidat et ses relations. cv = document MongoDB."""
    _executer(CYPHER_CANDIDATS, lot=[_preparer_cv(cv)])


def ajouter_offre(offre):
    """Ajoute (ou met à jour) une offre et ses relations."""
    _executer(CYPHER_OFFRES, lot=[_preparer_offre(offre)])


def supprimer_candidat(cv_id):
    """Supprime un candidat et toutes ses relations. Retourne True s'il existait."""
    res = _executer("MATCH (p:Candidat {id: $id}) DETACH DELETE p RETURN count(p) AS n", id=cv_id)
    return res[0]["n"] > 0


def supprimer_offre(offre_id):
    res = _executer("MATCH (f:Offre {id: $id}) DETACH DELETE f RETURN count(f) AS n", id=offre_id)
    return res[0]["n"] > 0


# --------------------------------------------------------------------------
# Requêtes (appelées par app.py, page Réseau)
# --------------------------------------------------------------------------
def compter_noeuds():
    """{'Candidat': 3000, 'Offre': 1000, ...}"""
    lignes = _executer("MATCH (n) RETURN labels(n)[0] AS type, count(*) AS nb ORDER BY nb DESC")
    return {l["type"]: l["nb"] for l in lignes}


def compter_relations():
    """Nombre de relations CONNAIT."""
    return _executer("MATCH ()-[r:CONNAIT]->() RETURN count(r) AS n")[0]["n"]


def cooptation(offre_id, limite=10, meme_domaine=True):
    """Candidats qui connaissent quelqu'un ayant travaillé dans l'entreprise qui recrute.

    meme_domaine=True : seulement les candidats du même domaine que l'offre.
    Retourne [{'id', 'nom', 'titre', 'entreprise', 'contacts': [noms], 'nb'}], plus connectés d'abord.
    """
    return _executer("""
        MATCH (o:Offre {id: $id})-[:PUBLIEE_PAR]->(e:Entreprise)
        MATCH (contact:Candidat)-[:A_TRAVAILLE_CHEZ]->(e)
        MATCH (c:Candidat)-[:CONNAIT]-(contact)
        WHERE NOT (c)-[:A_TRAVAILLE_CHEZ]->(e)
          AND (NOT $meme_domaine OR c.domaine = o.domaine)
        RETURN c.id AS id, c.nom AS nom, c.titre AS titre, e.nom AS entreprise,
               collect(DISTINCT contact.nom) AS contacts, count(DISTINCT contact) AS nb
        ORDER BY nb DESC LIMIT $limite""", id=offre_id, limite=limite, meme_domaine=meme_domaine)


def info_candidat(cv_id):
    """{'id', 'nom', 'titre'} ou None."""
    res = _executer("MATCH (p:Candidat {id: $id}) RETURN p.id AS id, p.nom AS nom, p.titre AS titre",
                    id=cv_id)
    return res[0] if res else None


def contacts(cv_id):
    """Relations directes (CONNAIT) d'un candidat : [{'id', 'nom', 'titre'}]."""
    return _executer("""
        MATCH (p:Candidat {id: $id})-[:CONNAIT]-(a:Candidat)
        RETURN a.id AS id, a.nom AS nom, a.titre AS titre ORDER BY a.nom""", id=cv_id)


def chemin(cv_a, cv_b, max_degres=6):
    """Plus court chemin entre deux candidats.
    Retourne {'ids': [...], 'noms': [...], 'degres': n} ou None (pas de chemin)."""
    max_degres = int(max_degres)   # entier imposé : il est inséré dans le texte de la requête
    res = _executer(f"""
        MATCH ch = shortestPath((a:Candidat {{id: $a}})-[:CONNAIT*..{max_degres}]-(b:Candidat {{id: $b}}))
        RETURN [n IN nodes(ch) | n.id] AS ids, [n IN nodes(ch) | n.nom] AS noms,
               length(ch) AS degres""", a=cv_a, b=cv_b)
    return res[0] if res else None


def contacts_dans_entreprise(offre_id, cv_ids):
    """Pour une liste de candidats (ex. le top 5 de ChromaDB), nombre de contacts
    ayant travaillé dans l'entreprise de l'offre : {'cv_0042': 2, 'cv_0101': 0, ...}"""
    lignes = _executer("""
        MATCH (o:Offre {id: $offre})-[:PUBLIEE_PAR]->(e:Entreprise)
        UNWIND $ids AS cid
        MATCH (c:Candidat {id: cid})
        OPTIONAL MATCH (c)-[:CONNAIT]-(contact:Candidat)-[:A_TRAVAILLE_CHEZ]->(e)
        RETURN c.id AS id, count(DISTINCT contact) AS nb""", offre=offre_id, ids=list(cv_ids))
    return {l["id"]: l["nb"] for l in lignes}


# --------------------------------------------------------------------------
# Utilisation en ligne de commande : python -m modules.graph_neo4j
#   -> charge le graphe à partir de MongoDB et affiche le bilan
# --------------------------------------------------------------------------
if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        bilan = charger_graphe()
        print(f"Graphe chargé : {bilan['candidats']} candidats, {bilan['offres']} offres, "
              f"{bilan['connait']} relations CONNAIT")
        for type_noeud, nb in bilan["noeuds_par_type"].items():
            print(f"  {type_noeud:<12} {nb}")
    except Neo4jConnectionError as erreur:
        raise SystemExit(f"[ERREUR] {erreur}")
    except Neo4jError as erreur:
        raise SystemExit(f"[ERREUR Cypher] {erreur}")
    finally:
        close_driver()