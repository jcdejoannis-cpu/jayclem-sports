"""Nageurs : classements mondiaux officiels de World Aquatics (api.worldaquatics.com, sans clé).

    GET https://api.worldaquatics.com/fina/rankings/swimming?gender=M&distance=100&stroke=FREESTYLE
        &poolConfiguration=LCM&year=2026&pageSize=50[&countryId=<identifiant France>]
Pour chaque épreuve individuelle en bassin de 50 m : les `rang_monde` premiers du monde (niveau international) et les
`rang_france` premiers Français (niveau national). Le club, la date de naissance et les identifiants de la source ne
sortent jamais d'ici ; l'année de naissance sert seulement à écarter les plus jeunes et à repérer les juniors.
"""
from __future__ import annotations

import logging

from .athletes_commun import SourceAthletes, nom_propre
from .base import SourceIndisponible

log = logging.getLogger("collecteur")

URL = "https://api.worldaquatics.com/fina/rankings/swimming"
EPREUVES = [("FREESTYLE", d) for d in (50, 100, 200, 400, 800, 1500)] + \
    [(n, d) for n in ("BACKSTROKE", "BREASTSTROKE", "BUTTERFLY") for d in (50, 100, 200)] + \
    [("MEDLEY", 200), ("MEDLEY", 400)]
GENRES = {"M": "hommes", "F": "femmes"}


class AthletesNatation(SourceAthletes):
    nom = "natation"
    cle_config = "natation"
    delai = 4.0  # World Aquatics refuse (429) au-delà d'environ 20 requêtes par minute

    def _classement(self, genre: str, nage: str, distance: int, annee: int, taille: int, pays_id: str | None):
        cle = f"{genre}-{nage}-{distance}-{'fra' if pays_id else 'monde'}"
        if self.hors_ligne:
            return self.fixtures.get(f"{self.nom}:{cle}", {"swimmingWorldRankings": []})
        params = {"gender": genre, "distance": distance, "stroke": nage, "poolConfiguration": "LCM",
                  "year": annee, "pageSize": taille}
        if pays_id:
            params["countryId"] = pays_id
        return self.get_json(URL, params=params)

    def athletes(self, reglages: dict) -> list[dict]:
        r = reglages.get("natation") or {}
        # Saison : l'année en cours à partir d'avril, sinon l'année précédente (classements encore vides en hiver).
        annee = self.maintenant.year if self.maintenant.month >= 4 else self.maintenant.year - 1
        age_min = int(reglages.get("age_min", 16))
        junior_max = int(r.get("age_junior_max", 18))
        sortie, echecs, appels = [], 0, 0
        for genre_source, genre in GENRES.items():
            for nage, distance in EPREUVES:
                for pays_id, taille, niveau in ((None, int(r.get("rang_monde", 50)), "international"),
                                                (r.get("france_id"), int(r.get("rang_france", 100)), "national")):
                    if niveau == "national" and not pays_id:
                        continue
                    appels += 1
                    try:
                        data = self._classement(genre_source, nage, distance, annee, taille, pays_id)
                    except SourceIndisponible as exc:
                        log.warning("%s", exc)
                        echecs += 1
                        continue
                    lignes = data.get("swimmingWorldRankings") if isinstance(data, dict) else None
                    for x in (lignes if isinstance(lignes, list) else [])[:taille]:
                        if not isinstance(x, dict):
                            continue
                        nation = str(x.get("participantCountryCode") or "")
                        if niveau == "national" and nation != "FRA":
                            continue
                        age = self.age(x.get("yearOfBirth"), self.maintenant.year)
                        if age is not None and age < age_min:
                            continue
                        nom = nom_propre(x.get("lastName"), x.get("firstName"))
                        if nom:
                            sortie.append({"sport": "natation", "nom": nom, "nation": nation, "genre": genre,
                                           "categorie": "junior" if age is not None and age <= junior_max else "senior",
                                           "niveau": niveau, "disciplines": ["bassin"]})
        if appels and echecs == appels:
            raise SourceIndisponible("natation : aucun classement disponible")
        log.info("natation : %d lignes de classement gardées", len(sortie))
        return sortie
