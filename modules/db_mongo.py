# -*- coding: utf-8 -*-
"""
modules/db_mongo.py - Couche MongoDB de la Plateforme de Recrutement Intelligent.

Base      : recruitment_db
Collections : cvs, offres

Configuration (variables d'environnement, toutes optionnelles) :
    MONGO_ENV      "local" (défaut) ou "docker"
    MONGO_URI      URI complète ; prioritaire sur MONGO_ENV
    MONGO_DB_NAME  nom de la base (défaut : recruitment_db)
    MONGO_TIMEOUT_MS  délai de sélection du serveur (défaut : 3000)

URI par défaut :
    local  -> mongodb://localhost:27017
    docker -> mongodb://mongodb:27017   (nom du service dans docker-compose)

Exemple pour les autres modules :
    from modules.db_mongo import get_all_cvs, get_all_offres, get_cvs_by_ids
"""

import functools
import json
import logging
import os
import uuid
from pathlib import Path

from pymongo import ASCENDING, MongoClient, ReplaceOne
from pymongo.errors import (BulkWriteError, DuplicateKeyError,
                            PyMongoError, ServerSelectionTimeoutError)

logger = logging.getLogger(__name__)

# --------------------------------------------------------------------------
# Configuration
# --------------------------------------------------------------------------
DB_NAME_DEFAUT = "recruitment_db"
COLLECTION_CVS = "cvs"
COLLECTION_OFFRES = "offres"

URI_PAR_ENV = {
    "local": "mongodb://localhost:27017",
    "docker": "mongodb://mongodb:27017",
}

# Index à créer : un index simple par champ réellement utilisé en filtre.
# `competences` est un tableau -> MongoDB crée automatiquement un index multikey.
CHAMPS_INDEXES = {
    "cvs": ["competences", "ville", "titre", "domaine"],
    "offres": ["competences_requises", "ville", "titre", "domaine"]
}

# Connexion mise en cache (une seule par processus et par (uri, base)).
_client = None
_db = None
_cle_connexion = None


# --------------------------------------------------------------------------
# Exceptions
# --------------------------------------------------------------------------
class MongoConnectionError(Exception):
    """MongoDB est injoignable ou mal configuré."""


class MongoOperationError(Exception):
    """Une opération MongoDB a échoué."""


class DocumentExistsError(Exception):
    """Un document avec le même _id existe déjà."""


def _gerer_erreurs(fonction):
    """Décorateur : convertit les erreurs PyMongo en MongoOperationError."""
    @functools.wraps(fonction)
    def enveloppe(*args, **kwargs):
        try:
            return fonction(*args, **kwargs)
        except (DocumentExistsError, MongoConnectionError, ValueError, TypeError):
            raise
        except PyMongoError as e:
            logger.error("Erreur MongoDB dans %s : %s", fonction.__name__, e)
            raise MongoOperationError(f"{fonction.__name__} : {e}") from e
    return enveloppe


# --------------------------------------------------------------------------
# Connexion
# --------------------------------------------------------------------------
def get_mongo_uri():
    """Retourne l'URI MongoDB selon MONGO_URI ou MONGO_ENV."""
    uri = os.getenv("MONGO_URI")
    if uri:
        return uri
    env = os.getenv("MONGO_ENV", "local").strip().lower()
    if env not in URI_PAR_ENV:
        raise MongoConnectionError(
            f"MONGO_ENV='{env}' invalide. Valeurs possibles : {list(URI_PAR_ENV)}")
    return URI_PAR_ENV[env]


def connect_mongo(uri=None, db_name=None):
    """Se connecte à MongoDB, sélectionne la base et crée les index.

    La connexion est mise en cache : appeler plusieurs fois la fonction ne
    crée pas de nouveaux clients. Retourne l'objet Database.
    Lève MongoConnectionError si le serveur est injoignable.
    """
    global _client, _db, _cle_connexion

    uri = uri or get_mongo_uri()
    db_name = db_name or os.getenv("MONGO_DB_NAME", DB_NAME_DEFAUT)
    cle = (uri, db_name)

    if _db is not None and _cle_connexion == cle:
        return _db

    close_connection()  # change de cible -> on ferme l'ancienne
    timeout = int(os.getenv("MONGO_TIMEOUT_MS", "3000"))
    try:
        client = MongoClient(uri, serverSelectionTimeoutMS=timeout)
        client.admin.command("ping")  # vérifie réellement la connexion
    except ServerSelectionTimeoutError as e:
        raise MongoConnectionError(
            f"Impossible de joindre MongoDB sur {uri}. Le serveur est-il démarré ? "
            f"(local : `mongod` ou `docker run -d -p 27017:27017 mongo:7`)") from e
    except PyMongoError as e:
        raise MongoConnectionError(f"Erreur de connexion MongoDB : {e}") from e

    _client, _db, _cle_connexion = client, client[db_name], cle
    create_indexes(_db)
    logger.info("Connecté à MongoDB (%s), base '%s'", uri, db_name)
    return _db


def close_connection():
    """Ferme la connexion en cache (utile pour les tests)."""
    global _client, _db, _cle_connexion
    if _client is not None:
        _client.close()
    _client = _db = _cle_connexion = None


def _col_cvs():
    return connect_mongo()[COLLECTION_CVS]


def _col_offres():
    return connect_mongo()[COLLECTION_OFFRES]


# --------------------------------------------------------------------------
# Index
# --------------------------------------------------------------------------
@_gerer_erreurs
def create_indexes(db=None):
    db = db if db is not None else connect_mongo()

    for nom_collection, champs in CHAMPS_INDEXES.items():
        for champ in champs:
            db[nom_collection].create_index(
                [(champ, ASCENDING)],
                name=f"idx_{champ}"
            )

# --------------------------------------------------------------------------
# Fonctions génériques internes
# --------------------------------------------------------------------------
def _verifier_document(doc, type_doc):
    if not isinstance(doc, dict):
        raise TypeError(f"{type_doc} doit être un dictionnaire, reçu : {type(doc).__name__}")


def _inserer(collection, doc, prefixe):
    """Insère un document ; génère un _id si absent ; refuse les doublons."""
    _verifier_document(doc, prefixe)
    doc = dict(doc)  # on ne modifie pas le dictionnaire de l'appelant
    doc.setdefault("_id", f"{prefixe}_{uuid.uuid4().hex[:8]}")
    try:
        collection.insert_one(doc)
    except DuplicateKeyError as e:
        raise DocumentExistsError(f"Le document '{doc['_id']}' existe déjà") from e
    return doc["_id"]


def _modifier(collection, doc_id, data):
    """Met à jour (champs fournis uniquement). Retourne True si trouvé."""
    _verifier_document(data, "data")
    data = {k: v for k, v in data.items() if k != "_id"}  # _id est immuable
    if not data:
        raise ValueError("Aucun champ à modifier")
    return collection.update_one({"_id": doc_id}, {"$set": data}).matched_count == 1


def _bulk_upsert(collection, documents):
    """Insertion en masse idempotente (upsert sur _id).

    Réexécuter l'opération ne crée aucun doublon : un document existant est
    remplacé par sa version la plus récente.
    Retourne {"recus", "inseres", "mis_a_jour", "ignores"}.
    """
    if not documents:
        return {"recus": 0, "inseres": 0, "mis_a_jour": 0, "ignores": 0}

    # Doublons dans le lot lui-même : on garde la dernière occurrence.
    uniques, ignores = {}, 0
    for doc in documents:
        _verifier_document(doc, "document")
        if "_id" not in doc:
            raise ValueError("Chaque document d'une insertion en masse doit avoir un _id")
        if doc["_id"] in uniques:
            ignores += 1
        uniques[doc["_id"]] = doc

    operations = [ReplaceOne({"_id": d["_id"]}, d, upsert=True) for d in uniques.values()]
    try:
        res = collection.bulk_write(operations, ordered=False)
    except BulkWriteError as e:
        raise MongoOperationError(f"Insertion en masse partielle : {e.details}") from e
    inseres = res.upserted_count
    return {
        "recus": len(documents),
        "inseres": inseres,
        "mis_a_jour": len(uniques) - inseres,
        "ignores": ignores,
    }


# --------------------------------------------------------------------------
# CV
# --------------------------------------------------------------------------
@_gerer_erreurs
def insert_cv(cv):
    """Insère un CV et retourne son _id (généré si absent).

    Lève DocumentExistsError si l'_id existe déjà.
    """
    return _inserer(_col_cvs(), cv, "cv")


@_gerer_erreurs
def get_cv_by_id(cv_id):
    """Retourne le CV (dict) ou None s'il n'existe pas."""
    return _col_cvs().find_one({"_id": cv_id})


@_gerer_erreurs
def get_all_cvs(filtre=None, projection=None, limit=0):
    """Retourne tous les CV (liste de dict), éventuellement filtrés.

    filtre     : filtre MongoDB optionnel, ex. {"ville": "Rabat"}
    projection : champs à retourner, ex. {"resume": 1, "titre": 1}
    limit      : nombre maximum de résultats (0 = pas de limite)
    """
    return list(_col_cvs().find(filtre or {}, projection, limit=limit))


@_gerer_erreurs
def get_cvs_by_ids(ids):
    """Retourne les CV dans EXACTEMENT l'ordre des identifiants reçus.

    - Indispensable pour ChromaDB : les ids arrivent classés par similarité.
    - Un id inconnu est ignoré (pas d'erreur, pas de trou).
    - Un id répété n'est retourné qu'une fois (à sa première position).
    """
    if not ids:
        return []
    ids_uniques = list(dict.fromkeys(ids))
    par_id = {d["_id"]: d for d in _col_cvs().find({"_id": {"$in": ids_uniques}})}
    return [par_id[i] for i in ids_uniques if i in par_id]


@_gerer_erreurs
def update_cv(cv_id, data):
    """Modifie les champs fournis. Retourne True si le CV existe, sinon False."""
    return _modifier(_col_cvs(), cv_id, data)


@_gerer_erreurs
def delete_cv(cv_id):
    """Supprime un CV. Retourne True s'il existait."""
    return _col_cvs().delete_one({"_id": cv_id}).deleted_count == 1


@_gerer_erreurs
def count_cvs():
    """Nombre de CV dans la base."""
    return _col_cvs().count_documents({})


# --------------------------------------------------------------------------
# Offres
# --------------------------------------------------------------------------
@_gerer_erreurs
def insert_offre(offre):
    """Insère une offre et retourne son _id (généré si absent)."""
    return _inserer(_col_offres(), offre, "offre")


@_gerer_erreurs
def get_offre_by_id(offre_id):
    """Retourne l'offre (dict) ou None."""
    return _col_offres().find_one({"_id": offre_id})


@_gerer_erreurs
def get_all_offres(filtre=None, projection=None, limit=0):
    """Retourne toutes les offres (liste de dict), éventuellement filtrées."""
    return list(_col_offres().find(filtre or {}, projection, limit=limit))


@_gerer_erreurs
def update_offre(offre_id, data):
    """Modifie les champs fournis. Retourne True si l'offre existe."""
    return _modifier(_col_offres(), offre_id, data)


@_gerer_erreurs
def delete_offre(offre_id):
    """Supprime une offre. Retourne True si elle existait."""
    return _col_offres().delete_one({"_id": offre_id}).deleted_count == 1


@_gerer_erreurs
def count_offres():
    """Nombre d'offres dans la base."""
    return _col_offres().count_documents({})


# --------------------------------------------------------------------------
# Insertion en masse
# --------------------------------------------------------------------------
@_gerer_erreurs
def bulk_insert_cvs(cvs):
    """Insère une liste de CV sans doublon (réexécutable à volonté).

    Retourne un bilan : {"recus", "inseres", "mis_a_jour", "ignores"}.
    """
    return _bulk_upsert(_col_cvs(), cvs)


@_gerer_erreurs
def bulk_insert_offres(offres):
    """Insère une liste d'offres sans doublon (réexécutable à volonté)."""
    return _bulk_upsert(_col_offres(), offres)



# --------------------------------------------------------------------------
# Utilisation en ligne de commande : python -m modules.db_mongo
# --------------------------------------------------------------------------


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    try:
        db = connect_mongo()
        print("Connexion MongoDB réussie !")
        print(f"Total en base : {count_cvs()} CV, {count_offres()} offres")

    except (MongoConnectionError, MongoOperationError) as erreur:
        raise SystemExit(f"[ERREUR] {erreur}")