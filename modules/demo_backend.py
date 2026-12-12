# -*- coding: utf-8 -*-
"""
modules/demo_backend.py - Mode démo : remplace les 4 bases par des équivalents en mémoire.

Utilisé automatiquement par l'interface (services.py) quand un service
(MongoDB, ChromaDB, Redis, Neo4j) ne répond pas, ou quand l'utilisateur force
le mode démo dans la barre latérale. Il lit dataset.json et reproduit les
mêmes fonctions que les vrais modules :

    Mongo  -> dictionnaires en mémoire
    Chroma -> similarité TF-IDF (texte) + couverture des compétences
    Redis  -> dictionnaire avec expiration (TTL)
    Neo4j  -> graphe CONNAIT généré avec la même logique que graph_neo4j.py
"""

import json
import random
import time
from collections import defaultdict, deque
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
TTL_CACHE = 600


class DemoBackend:
    def __init__(self, seed=42):
        donnees = json.loads((RACINE / "dataset.json").read_text(encoding="utf-8"))
        self.cvs = {c["_id"]: c for c in donnees["cvs"]}
        self.offres = {o["_id"]: o for o in donnees["offres"]}
        self._cache = {}                         # offre_id -> (expiration, résultats)
        self._populaires = defaultdict(int)      # offre_id -> nb de recherches
        self._index_a_jour = False
        self._rng = random.Random(seed)
        self._construire_reseau()

    # ------------------------------------------------------------------
    # MongoDB (équivalent)
    # ------------------------------------------------------------------
    def get_all_cvs(self):
        return list(self.cvs.values())

    def get_all_offres(self):
        return list(self.offres.values())

    def get_cvs_by_ids(self, ids):
        return [self.cvs[i] for i in dict.fromkeys(ids) if i in self.cvs]

    def get_offre_by_id(self, offre_id):
        return self.offres.get(offre_id)

    def ajouter_cv(self, cv):
        cv = dict(cv)
        cv.setdefault("_id", f"cv_{len(self.cvs) + 1:04d}")
        self.cvs[cv["_id"]] = cv
        self._index_a_jour = False
        self._connecter(cv["_id"])
        return cv["_id"]

    def ajouter_offre(self, offre):
        offre = dict(offre)
        offre.setdefault("_id", f"offre_{len(self.offres) + 1:04d}")
        self.offres[offre["_id"]] = offre
        return offre["_id"]

    # ------------------------------------------------------------------
    # ChromaDB (équivalent) : TF-IDF + couverture des compétences
    # ------------------------------------------------------------------
    def _assurer_index(self):
        if self._index_a_jour:
            return
        from sklearn.feature_extraction.text import TfidfVectorizer
        self._ids = list(self.cvs)
        textes = [self.cvs[i].get("resume", "") for i in self._ids]
        self._vec = TfidfVectorizer(strip_accents="unicode", sublinear_tf=True, ngram_range=(1, 2))
        self._mat = self._vec.fit_transform(textes)
        self._comp = [set(self.cvs[i].get("competences") or []) for i in self._ids]
        self._index_a_jour = True

    def search_top5(self, offre, k=5):
        """[{'id': 'cv_0042', 'score': 0.83}, ...] — même format que vector_search.search_top5."""
        import numpy as np
        from sklearn.metrics.pairwise import linear_kernel
        self._assurer_index()
        requises = set(offre.get("competences_requises") or [])
        cos = linear_kernel(self._vec.transform([offre.get("description", "")]), self._mat).ravel()
        couverture = np.array([len(requises & s) / len(requises) if requises else 0.0
                               for s in self._comp])
        score = 0.55 * np.minimum(1.0, cos * 1.8) + 0.45 * couverture
        meilleurs = np.argsort(-score)[:k]
        return [{"id": self._ids[i], "score": round(float(score[i]), 4)} for i in meilleurs]

    # ------------------------------------------------------------------
    # Redis (équivalent)
    # ------------------------------------------------------------------
    def cache_get(self, offre_id):
        entree = self._cache.get(offre_id)
        if entree and entree[0] > time.time():
            return entree[1]
        self._cache.pop(offre_id, None)
        return None

    def cache_set(self, offre_id, resultats, ttl=TTL_CACHE):
        self._cache[offre_id] = (time.time() + ttl, resultats)

    def cache_invalidate(self):
        n = len(self._cache)
        self._cache.clear()
        return n

    def cache_stats(self):
        actives = sum(1 for e in self._cache.values() if e[0] > time.time())
        return {"cles_en_cache": actives, "memoire_utilisee": f"{actives * 0.4:.1f}K"}

    def enregistrer_consultation(self, offre_id):
        self._populaires[offre_id] += 1

    def populaires(self, n=5):
        classement = sorted(self._populaires.items(), key=lambda x: -x[1])[:n]
        return [(k, float(v)) for k, v in classement]

    # ------------------------------------------------------------------
    # Neo4j (équivalent) : réseau CONNAIT
    # ------------------------------------------------------------------
    @staticmethod
    def _entreprises(cv):
        return [e.get("entreprise") for e in (cv.get("experiences") or []) if e.get("entreprise")]

    def _construire_reseau(self):
        rng = random.Random(42)
        par_ecole, par_entreprise = defaultdict(list), defaultdict(list)
        for cid, c in self.cvs.items():
            ecole = (c.get("formation") or {}).get("ecole")
            if ecole:
                par_ecole[ecole].append(cid)
            for e in self._entreprises(c):
                par_entreprise[e].append(cid)
        self._par_ecole, self._par_entreprise = par_ecole, par_entreprise
        self._voisins = defaultdict(set)
        tous = list(self.cvs)
        for cid, c in self.cvs.items():
            ecole = (c.get("formation") or {}).get("ecole")
            proches = list(par_ecole.get(ecole, []))
            for e in self._entreprises(c):
                proches += par_entreprise[e]
            for _ in range(rng.randint(2, 6)):
                source = proches if proches and rng.random() < 0.8 else tous
                autre = rng.choice(source)
                if autre != cid:
                    self._voisins[cid].add(autre)
                    self._voisins[autre].add(cid)

    def _connecter(self, cv_id):
        c = self.cvs[cv_id]
        ecole = (c.get("formation") or {}).get("ecole")
        proches = [i for i in self._par_ecole.get(ecole, []) if i != cv_id] or list(self.cvs)
        for autre in self._rng.sample(proches, min(3, len(proches))):
            self._voisins[cv_id].add(autre)
            self._voisins[autre].add(cv_id)
        if ecole:
            self._par_ecole[ecole].append(cv_id)
        for e in self._entreprises(c):
            self._par_entreprise[e].append(cv_id)

    def _info(self, cid):
        c = self.cvs[cid]
        return {"id": cid, "nom": c.get("nom"), "titre": c.get("titre")}

    def info_candidat(self, cv_id):
        return self._info(cv_id) if cv_id in self.cvs else None

    def contacts(self, cv_id):
        return sorted((self._info(i) for i in self._voisins.get(cv_id, ())), key=lambda x: x["nom"] or "")

    def chemin(self, cv_a, cv_b, max_degres=6):
        if cv_a not in self.cvs or cv_b not in self.cvs:
            return None
        precedent, file = {cv_a: None}, deque([(cv_a, 0)])
        while file:
            courant, profondeur = file.popleft()
            if courant == cv_b:
                ids = []
                while courant is not None:
                    ids.append(courant)
                    courant = precedent[courant]
                ids.reverse()
                return {"ids": ids, "noms": [self.cvs[i]["nom"] for i in ids], "degres": len(ids) - 1}
            if profondeur >= max_degres:
                continue
            for v in self._voisins.get(courant, ()):
                if v not in precedent:
                    precedent[v] = courant
                    file.append((v, profondeur + 1))
        return None

    def _anciens(self, offre_id):
        offre = self.offres.get(offre_id)
        if not offre:
            return None, set()
        entreprise = offre.get("entreprise")
        return offre, set(self._par_entreprise.get(entreprise, []))

    def cooptation(self, offre_id, limite=10, meme_domaine=True):
        offre, anciens = self._anciens(offre_id)
        if not offre:
            return []
        compteur = defaultdict(set)
        for contact in anciens:
            for c in self._voisins.get(contact, ()):
                if c not in anciens and (not meme_domaine or self.cvs[c].get("domaine") == offre.get("domaine")):
                    compteur[c].add(contact)
        lignes = []
        for c, liste in sorted(compteur.items(), key=lambda x: -len(x[1]))[:limite]:
            lignes.append({"id": c, "nom": self.cvs[c]["nom"], "titre": self.cvs[c]["titre"],
                           "entreprise": offre.get("entreprise"),
                           "contacts": [self.cvs[i]["nom"] for i in liste], "nb": len(liste)})
        return lignes

    def contacts_dans_entreprise(self, offre_id, cv_ids):
        _, anciens = self._anciens(offre_id)
        return {c: len([v for v in self._voisins.get(c, ()) if v in anciens]) for c in cv_ids}

    def compter_noeuds(self):
        cvs, offres = self.cvs.values(), self.offres.values()
        entreprises = {e for c in cvs for e in self._entreprises(c)} | {o.get("entreprise") for o in offres}
        competences = {s for c in cvs for s in c.get("competences", [])} | \
                      {s for o in offres for s in o.get("competences_requises", [])}
        villes = {c.get("ville") for c in cvs} | {o.get("ville") for o in offres}
        ecoles = {(c.get("formation") or {}).get("ecole") for c in cvs}
        return {"Candidat": len(self.cvs), "Offre": len(self.offres),
                "Entreprise": len(entreprises - {None}), "Compétence": len(competences),
                "Ville": len(villes - {None}), "École": len(ecoles - {None})}

    def compter_relations(self):
        return sum(len(v) for v in self._voisins.values()) // 2
