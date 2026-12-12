"""Test de lecture MongoDB / ChromaDB, sans réindexation massive."""
from modules import db_mongo as mongo, vector_search as vector
from time import perf_counter


def main():
    cvs, offres = mongo.get_all_cvs(), mongo.get_all_offres()
    for nom, docs in (("cvs", cvs), ("offres", offres)):
        col = vector._get_client().get_collection(nom)
        ids = set(col.get(include=[])["ids"])
        attendus = {str(d["_id"]) for d in docs}
        print(f"{nom}: MongoDB={len(attendus)}, ChromaDB={len(ids)}")
        if ids != attendus:
            raise ValueError(f"{nom}: {len(attendus-ids)} manquants, {len(ids-attendus)} supplémentaires")
        if (col.metadata or {}).get("hnsw:space") != "cosine":
            raise ValueError(f"{nom}: index non configuré en cosinus")
    if not offres or not cvs:
        raise ValueError("Données absentes")
    offre = offres[0]
    t = perf_counter()
    resultats = vector.search_top5(offre)
    print(f"Offre : {offre['titre']} — {(perf_counter()-t)*1000:.2f} ms")
    fiches = mongo.get_cvs_by_ids([r['id'] for r in resultats])
    assert len(fiches) == len(resultats) == min(5, len(cvs))
    for r, cv in zip(resultats, fiches):
        assert r['id'] == cv['_id']
        print(cv['_id'], cv['titre'], r['score'])


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        raise SystemExit(f"Test échoué : {e}")
