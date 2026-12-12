# -*- coding: utf-8 -*-
"""
seed_db.py - Charge dataset.json dans les 4 bases (à lancer une fois après `docker compose up -d`).

    python seed_db.py                 # tout charger
    python seed_db.py --sans-vecteurs # ignorer ChromaDB (évite le téléchargement du modèle d'embeddings)

Ordre : MongoDB -> ChromaDB -> Neo4j. Le script est réexécutable sans créer de doublons.
"""
import argparse
import json
from pathlib import Path

RACINE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--sans-vecteurs", action="store_true", help="ne pas indexer dans ChromaDB")
    args = parser.parse_args()

    donnees = json.loads((RACINE / "dataset.json").read_text(encoding="utf-8"))
    cvs, offres = donnees["cvs"], donnees["offres"]
    print(f"{len(cvs)} CV et {len(offres)} offres à charger")

    from modules import db_mongo
    print("MongoDB :", db_mongo.bulk_insert_cvs(cvs), db_mongo.bulk_insert_offres(offres))

    if not args.sans_vecteurs:
        from modules import vector_search
        # MongoDB est la source de vérité, pas le fichier JSON.
        cvs = db_mongo.get_all_cvs()
        offres = db_mongo.get_all_offres()
        vector_search.index_many(cvs, "cvs")
        vector_search.index_many(offres, "offres")
        # Les anciens résultats ne correspondent plus forcément aux vecteurs.
        try:
            from modules import cache_redis
            cache_redis.invalidate_all_cache()
        except Exception as e:
            print(f"Attention : cache Redis non invalidé : {e}")

    from modules import graph_neo4j
    bilan = graph_neo4j.charger_graphe(cvs, offres)
    print("Neo4j :", bilan)
    graph_neo4j.close_driver()
    print("Terminé. Lancez l'interface avec : streamlit run app.py")


if __name__ == "__main__":
    main()
