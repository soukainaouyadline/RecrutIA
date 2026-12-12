"""
  ChromaDB : base vectorielle + recherche sémantique des 5 meilleurs candidats.
"""
import chromadb
from sentence_transformers import SentenceTransformer

CHROMA_HOST = "localhost"
CHROMA_PORT = 8000
MODEL_NAME = "paraphrase-multilingual-MiniLM-L12-v2"  # 384 dimensions, multilingue

_model = None
_client = None


def get_model():
    """Charge le modèle une seule fois (le chargement est long)."""
    global _model
    if _model is None:
        _model = SentenceTransformer(MODEL_NAME)
    return _model


def _get_client():
    global _client
    if _client is None:
        _client = chromadb.HttpClient(host=CHROMA_HOST, port=CHROMA_PORT)
    return _client


def _collection(nom: str):
    # cosine -> distance = 1 - similarité cosinus
    return _get_client().get_or_create_collection(nom, metadata={"hnsw:space": "cosine"})


def embed(textes: list, batch_size: int = 64) -> list:
    """Vectorisation par lots."""
    vecs = get_model().encode(textes, batch_size=batch_size, show_progress_bar=False,
                              normalize_embeddings=True)
    return vecs.tolist()


def identifiant(document):
    return str(document.get("_id") or document["id"])


def texte_cv(cv):
    return " ".join([cv.get("titre") or "", ", ".join(cv.get("competences") or []),
                     cv.get("resume") or cv.get("texte") or ""])


def texte_offre(offre):
    return " ".join([offre.get("titre") or "", ", ".join(offre.get("competences_requises") or []),
                     offre.get("description") or offre.get("texte") or ""])


def index_cv(cv):
    index_many([cv], "cvs")


def index_offre(offre):
    index_many([offre], "offres")


def index_many(items, nom_collection, lot=256):
    """Indexe les documents MongoDB par lots, sans doublons."""
    if nom_collection not in ("cvs", "offres") or lot <= 0:
        raise ValueError("Collection ou taille de lot invalide")
    col = _collection(nom_collection)
    preparer = texte_cv if nom_collection == "cvs" else texte_offre
    for i in range(0, len(items), lot):
        morceau = items[i:i + lot]
        textes = [preparer(x) for x in morceau]
        col.upsert(ids=[identifiant(x) for x in morceau], embeddings=embed(textes),
                   documents=textes, metadatas=[{"titre": x.get("titre") or "", "ville": x.get("ville") or ""} for x in morceau])
        print(f"{nom_collection}: {min(i + lot, len(items))}/{len(items)} indexés")


def reset():
    """Supprime uniquement les deux collections vectorielles."""
    client = _get_client()
    noms = [c.name for c in client.list_collections()]
    for nom in ("cvs", "offres"):
        if nom in noms:
            client.delete_collection(nom)


def search_top5(offre, k=5):
    """Réutilise le vecteur de l'offre, puis retourne les IDs et scores."""
    cvs = _collection("cvs")
    k = min(k, cvs.count())
    if k <= 0:
        return []
    texte = texte_offre(offre)
    if offre.get("_id") or offre.get("id"):
        offres = _collection("offres")
        oid = identifiant(offre)
        r = offres.get(ids=[oid], include=["embeddings", "documents"])
        # Réindexer si le texte de l'offre a changé ou si elle est absente.
        if not r["ids"] or r["documents"][0] != texte:
            index_offre(offre)
            r = offres.get(ids=[oid], include=["embeddings"])
        v = r["embeddings"][0]
        vecteur = v.tolist() if hasattr(v, "tolist") else v
    else:
        # Compatibilité avec une recherche libre sans identifiant.
        vecteur = embed([texte])[0]
    res = cvs.query(query_embeddings=[vecteur], n_results=k, include=["distances"])
    return [{"id": i, "score": round(1 - d, 4)}
            for i, d in zip(res["ids"][0], res["distances"][0])]
