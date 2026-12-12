import json
import time
import redis

# Connexion à Redis (port 6379 défini dans docker-compose.yml)
redis_client = redis.Redis(
    host="localhost",
    port=6379,
    db=0,
    decode_responses=True
)

def get_cached_top5(offre_id: str) -> list[dict] | None:
    """1. Vérifie si le Top 5 est déjà en mémoire (Cache HIT) ou non (Cache MISS)."""
    cle = f"top5:{offre_id}"
    donnees = redis_client.get(cle)
    if donnees:
        return json.loads(donnees)
    return None

def set_cached_top5(offre_id: str, resultats: list[dict], ttl: int = 600) -> None:
    """2. Stocke le Top 5 en JSON dans Redis avec expiration automatique (TTL en secondes)."""
    cle = f"top5:{offre_id}"
    redis_client.setex(
        name=cle,
        time=ttl,
        value=json.dumps(resultats, ensure_ascii=False)
    )

def invalidate_all_cache() -> int:
    """3. Supprime les caches Top 5 quand un nouveau CV est ajouté."""
    cles = list(redis_client.scan_iter("top5:*"))
    if cles:
        return redis_client.delete(*cles)
    return 0

def enregistrer_consultation_offre(offre_id: str) -> None:
    """4. (Bonus) Incrémente le compteur de popularité d'une offre via un Sorted Set (ZSET)."""
    redis_client.zincrby("popularite_offres", 1, offre_id)

def get_offres_populaires(top_n: int = 5) -> list[tuple[str, float]]:
    """Retourne les offres les plus recherchées avec leur nombre de vues."""
    return redis_client.zrevrange("popularite_offres", 0, top_n - 1, withscores=True)

def get_cache_stats() -> dict:
    """Retourne l'état de Redis pour l'affichage dans Streamlit et le rapport."""
    info = redis_client.info("memory")
    cles_actives = len(list(redis_client.scan_iter("top5:*")))
    return {
        "cles_en_cache": cles_actives,
        "memoire_utilisee": info.get("used_memory_human", "0B")
    }

# --- TEST AUTONOME (Lance ce fichier pour vérifier que tout marche) ---
if __name__ == "__main__":
    print("🚀 Démarrage du test Redis (Karima)...")
    invalidate_all_cache()

    offre = "offre_0001"
    simulation_resultat = [
        {"id": "cv_0012", "nom": "Sara Bennani", "score": 92.4},
        {"id": "cv_0089", "nom": "Youssef Alami", "score": 88.1}
    ]

    # Test 1 : Première recherche (Cache MISS)
    t0 = time.perf_counter()
    res = get_cached_top5(offre)
    if res is None:
        time.sleep(0.20)  # On simule le travail lent d'Aya + Soukaina + Hajar (200 ms)
        set_cached_top5(offre, simulation_resultat, ttl=120)
        res = simulation_resultat
    enregistrer_consultation_offre(offre)
    t_miss = (time.perf_counter() - t0) * 1000

    # Test 2 : Deuxième recherche identique (Cache HIT)
    t0 = time.perf_counter()
    res_rapide = get_cached_top5(offre)
    enregistrer_consultation_offre(offre)
    t_hit = (time.perf_counter() - t0) * 1000

    print(f"❌ 1er appel (Cache MISS) : {t_miss:.2f} ms")
    print(f"⚡ 2e appel  (Cache HIT)  : {t_hit:.2f} ms")
    print(f"🔥 Accélération           : x{t_miss / t_hit:.0f} plus rapide !")
    print(f"📊 Stats Redis            : {get_cache_stats()}")
    print(f"🏆 Offres populaires      : {get_offres_populaires()}")