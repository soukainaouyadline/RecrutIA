# Interface RecrutIA

Interface web (Streamlit) de la plateforme de recrutement : tableau de bord, matching offre → 5 meilleurs
profils, réseau de contacts, exploration, publication et page d'architecture.

## Lancer l'interface

**Mode démo (sans Docker)** : tout tourne sur `dataset.json`, en mémoire.

    pip install -r requirements.txt
    streamlit run app.py

**Mode réel (4 bases)** :

    docker compose up -d
    python seed_db.py            # une seule fois ; ajoutez --sans-vecteurs pour sauter ChromaDB
    streamlit run app.py

L'interface détecte chaque base séparément : si Redis est éteint mais pas Neo4j, seul Redis passe en démo.
L'état de chaque base est visible dans la barre latérale ; le bouton « Forcer le mode démo » force la bascule.

## Organisation

| Fichier | Rôle |
|---|---|
| `app.py` | Point d'entrée et navigation |
| `services.py` | Pont vers les 4 bases (réelle ou démo) et orchestration du matching |
| `modules/demo_backend.py` | Équivalent en mémoire de Mongo, Chroma, Redis, Neo4j |
| `ui/theme.py` | Palette, CSS et composants visuels |
| `views/*.py` | Une page par fichier |
| `seed_db.py` | Chargement de `dataset.json` dans les 4 bases |
| `.streamlit/config.toml` | Thème Streamlit |

Vos modules `db_mongo.py`, `vector_search.py`, `cache_redis.py` et `graph_neo4j.py` ne sont pas modifiés.
