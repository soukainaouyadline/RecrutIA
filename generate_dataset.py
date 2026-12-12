#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
generate_dataset.py - Préparation des données existantes (Membre 1 : MongoDB).

Ce script NE GÉNÈRE AUCUNE donnée fictive. Il se contente de :
  1. charger les CSV réels des CV et des offres ;
  2. nettoyer et uniformiser les champs ;
  3. transformer les compétences / langues en listes ;
  4. regrouper l'école et le niveau dans un sous-document « formation » ;
  5. récupérer les « experiences » (présentes uniquement dans cvs.json) ;
  6. conserver les identifiants d'origine (cv_0001, offre_0001...) : ils sont
     déjà uniques et stables, les changer casserait la correspondance avec
     les fichiers sources ;
  7. écrire le résultat dans dataset.json.

Les CSV originaux ne sont jamais modifiés (lecture seule).

Utilisation :
    python generate_dataset.py
    python generate_dataset.py --cvs-csv data/cvs.csv --offres-csv data/offres.csv \
                               --cvs-json data/cvs.json --output dataset.json
"""

import argparse
import csv
import json
import sys
import unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parent

# Colonnes attendues dans les CSV (vérifiées au chargement : on ne suppose rien).
COLONNES_CV = ["id", "nom", "ville", "titre", "domaine", "competences",
               "annees_experience", "ecole", "niveau", "langues", "resume"]
COLONNES_OFFRE = ["id", "titre", "entreprise", "ville", "domaine", "contrat",
                  "competences_requises", "experience_min", "salaire_mad",
                  "description"]

SEPARATEUR_LISTE = ";"


# --------------------------------------------------------------------------
# Fonctions utilitaires de nettoyage
# --------------------------------------------------------------------------
def nettoyer_texte(valeur):
    """Normalise un texte (Unicode NFC, espaces de bord supprimés).

    Retourne None si la valeur est absente ou vide : on n'invente rien.
    Le contenu interne (résumés, descriptions) n'est jamais tronqué.
    """
    if valeur is None:
        return None
    texte = unicodedata.normalize("NFC", str(valeur)).strip()
    return texte if texte else None


def vers_liste(valeur):
    """Convertit « A;B;C » en ['A', 'B', 'C'].

    Les éléments vides sont ignorés et les doublons supprimés
    (l'ordre d'origine est conservé).
    """
    texte = nettoyer_texte(valeur)
    if texte is None:
        return []
    resultat, vus = [], set()
    for element in texte.split(SEPARATEUR_LISTE):
        element = nettoyer_texte(element)
        if element and element.casefold() not in vus:
            vus.add(element.casefold())
            resultat.append(element)
    return resultat


def vers_entier(valeur):
    """Convertit en int ; None si absent (jamais de valeur par défaut)."""
    texte = nettoyer_texte(valeur)
    if texte is None:
        return None
    try:
        return int(float(texte))
    except ValueError:
        return None


# --------------------------------------------------------------------------
# Chargement des fichiers
# --------------------------------------------------------------------------
def lire_csv(chemin, colonnes_attendues):
    """Lit un CSV (UTF-8) et vérifie que les colonnes attendues existent."""
    chemin = Path(chemin)
    if not chemin.is_file():
        sys.exit(f"[ERREUR] Fichier introuvable : {chemin}")
    with chemin.open(encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f)
        manquantes = [c for c in colonnes_attendues if c not in (lecteur.fieldnames or [])]
        if manquantes:
            sys.exit(f"[ERREUR] {chemin.name} : colonnes absentes {manquantes}")
        return list(lecteur)


def lire_json(chemin):
    """Lit un JSON optionnel ; retourne None s'il n'existe pas."""
    chemin = Path(chemin)
    if not chemin.is_file():
        return None
    with chemin.open(encoding="utf-8") as f:
        return json.load(f)


def verifier_ids_uniques(documents, type_doc):
    """Interrompt le script si deux documents ont le même _id."""
    ids = [d["_id"] for d in documents]
    doublons = {i for i in ids if ids.count(i) > 1}
    if doublons:
        sys.exit(f"[ERREUR] Identifiants {type_doc} en double : {sorted(doublons)[:5]}")


# --------------------------------------------------------------------------
# Transformation CV
# --------------------------------------------------------------------------
def transformer_experiences(brutes):
    """Normalise la liste d'expériences issue du JSON (poste, entreprise, durée).

    Tous les champs présents sont conservés, même inattendus.
    """
    resultat = []
    for exp in brutes or []:
        propre = {}
        for cle, val in exp.items():
            propre[cle] = nettoyer_texte(val) if isinstance(val, str) else val
        resultat.append(propre)
    return resultat


def transformer_cv(ligne, experiences_json):
    """Transforme une ligne CSV de CV en document MongoDB."""
    return {
        "_id": nettoyer_texte(ligne["id"]),
        "nom": nettoyer_texte(ligne["nom"]),
        "ville": nettoyer_texte(ligne["ville"]),
        "titre": nettoyer_texte(ligne["titre"]),
        "domaine": nettoyer_texte(ligne["domaine"]),
        "competences": vers_liste(ligne["competences"]),
        "annees_experience": vers_entier(ligne["annees_experience"]),
        "formation": {
            "ecole": nettoyer_texte(ligne["ecole"]),
            "niveau": nettoyer_texte(ligne["niveau"]),
        },
        "langues": vers_liste(ligne["langues"]),
        "experiences": transformer_experiences(experiences_json),
        "resume": nettoyer_texte(ligne["resume"]),
    }


# --------------------------------------------------------------------------
# Transformation offres
# --------------------------------------------------------------------------
def transformer_offre(ligne):
    """Transforme une ligne CSV d'offre en document MongoDB.

    `competences_requises` est renommé `competences` pour avoir le même nom
    de champ que dans les CV (utile pour le rapprochement et l'indexation).
    `salaire_mad` vide -> null (146 offres n'ont pas de salaire).
    """
    return {
        "_id": nettoyer_texte(ligne["id"]),
        "titre": nettoyer_texte(ligne["titre"]),
        "entreprise": nettoyer_texte(ligne["entreprise"]),
        "ville": nettoyer_texte(ligne["ville"]),
        "domaine": nettoyer_texte(ligne["domaine"]),
        "contrat": nettoyer_texte(ligne["contrat"]),
        "competences_requises": vers_liste(ligne["competences_requises"]),
        "experience_min": vers_entier(ligne["experience_min"]),
        "salaire_mad": vers_entier(ligne["salaire_mad"]),
        "description": nettoyer_texte(ligne["description"]),
    }


# --------------------------------------------------------------------------
# Contrôles de cohérence CSV <-> JSON (information, ne modifie rien)
# --------------------------------------------------------------------------
def comparer_cvs_csv_json(cvs,cvs_json):
    """Compare les CV issus du CSV avec cvs.json et affiche les écarts."""
    json_par_id = {d["_id"]: d for d in cvs_json}
    ecarts = 0
    for cv in cvs:
        autre = json_par_id.get(cv["_id"])
        if autre is None:
            ecarts += 1
            continue
        for champ in ("nom", "ville", "titre", "domaine", "competences",
                      "annees_experience", "formation", "langues", "resume"):
            if cv[champ] != autre.get(champ):
                ecarts += 1
    absents_csv = set(json_par_id) - {c["_id"] for c in cvs}
    print(f"  Contrôle CSV/JSON des CV : {ecarts} écart(s), "
          f"{len(absents_csv)} CV présent(s) seulement dans le JSON")
    return absents_csv


def comparer_offres_csv_json(offres, offres_json):
    """Compare les offres issues du CSV avec offres.json."""
    json_par_id = {d["_id"]: d for d in offres_json}
    ecarts = 0
    for o in offres:
        autre = json_par_id.get(o["_id"])
        if autre is None:
            ecarts += 1
            continue
        if (o["competences_requises"] != autre.get("competences_requises")
                or o["salaire_mad"] != autre.get("salaire_mad")
                or o["description"] != autre.get("description")):
            ecarts += 1
    print(f"  Contrôle CSV/JSON des offres : {ecarts} écart(s)")


# --------------------------------------------------------------------------
# Programme principal
# --------------------------------------------------------------------------
def construire_dataset(cvs_csv, offres_csv, cvs_json=None, offres_json=None):
    """Construit le dictionnaire {'cvs': [...], 'offres': [...]}."""
    lignes_cv = lire_csv(cvs_csv, COLONNES_CV)
    lignes_offre = lire_csv(offres_csv, COLONNES_OFFRE)
    donnees_cv_json = lire_json(cvs_json) if cvs_json else None
    donnees_offre_json = lire_json(offres_json) if offres_json else None

    # Expériences : uniquement disponibles dans cvs.json
    experiences = {}
    if donnees_cv_json is not None:
        experiences = {d["_id"]: d.get("experiences", []) for d in donnees_cv_json}
    else:
        print("  [ATTENTION] cvs.json absent : 'experiences' restera vide.")

    cvs = [transformer_cv(l, experiences.get(nettoyer_texte(l["id"]))) for l in lignes_cv]
    offres = [transformer_offre(l) for l in lignes_offre]

    verifier_ids_uniques(cvs, "CV")
    verifier_ids_uniques(offres, "offres")

    if donnees_cv_json is not None:
        comparer_cvs_csv_json(cvs, donnees_cv_json)
    if donnees_offre_json is not None:
        comparer_offres_csv_json(offres, donnees_offre_json)
    return {"cvs": cvs, "offres": offres}


def main():
    parser = argparse.ArgumentParser(description="Prépare dataset.json à partir des CSV existants.")
    parser.add_argument("--cvs-csv", default=str(RACINE / "cvs.csv"))
    parser.add_argument("--offres-csv", default=str(RACINE / "offres.csv"))
    parser.add_argument("--cvs-json", default=str(RACINE / "cvs.json"))
    parser.add_argument("--offres-json", default=str(RACINE / "offres.json"))
    parser.add_argument("--output", default=str(RACINE / "dataset.json"))
    args = parser.parse_args()

    print("Préparation du dataset à partir des fichiers existants...")
    dataset = construire_dataset(args.cvs_csv, args.offres_csv, args.cvs_json, args.offres_json)

    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(dataset, f, ensure_ascii=False, indent=2)

    nb_exp = sum(len(c["experiences"]) for c in dataset["cvs"])
    print(f"OK : {len(dataset['cvs'])} CV ({nb_exp} expériences), "
          f"{len(dataset['offres'])} offres -> {args.output}")


if __name__ == "__main__":
    main()
