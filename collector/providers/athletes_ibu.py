"""Biathlètes : liste publique des athlètes du site officiel de l'IBU (api.biathlonworld.com, sans clé).

    GET https://api.biathlonworld.com/content/v1/athletes?nat=FRA&page=N&pageSize=20
C'est la liste qu'affiche biathlonworld.com (page « Athletes »). L'API de résultats de l'IBU (biathlonresults.com)
exige une authentification (401) : on ne la contourne pas.

La liste contient tous les inscrits, des enfants aux anciens : on garde les 19 à 40 ans (réglable), calculés à partir de
l'identifiant IBU, qui contient la date de naissance. Cet identifiant n'est JAMAIS publié : seuls le nom, la nation et
le genre sortent d'ici. Les biathlètes sont rattachés au sport « ski » (le biathlon est une discipline du ski).
"""
from __future__ import annotations

import logging
import re

from .athletes_commun import SourceAthletes, nom_propre
from .base import SourceIndisponible

log = logging.getLogger("collecteur")

URL = "https://api.biathlonworld.com/content/v1/athletes"
TAILLE_PAGE = 20      # la source ne renvoie pas plus de 20 athlètes par page
MAX_PAGES = 100
_ANNEE_DANS_ID = re.compile(r"^BT[A-Z]{3}\d{5}(\d{4})\d{2}$")  # BT + nation + sexe, jour, mois + année + n°
GENRES = {"M": "hommes", "W": "femmes"}


class AthletesIBU(SourceAthletes):
    nom = "ibu"
    cle_config = "ibu"
    delai = 1.0

    def _page(self, nation: str, page: int):
        if self.hors_ligne:
            return self._fixture(f"{nation}-{page}")
        return self.get_json(URL, params={"nat": nation, "page": page, "pageSize": TAILLE_PAGE})

    def athletes(self, reglages: dict) -> list[dict]:
        r = reglages.get("ibu") or {}
        age_min = max(int(reglages.get("age_min", 16)), int(r.get("age_min", 19)))
        age_max = int(r.get("age_max", 40))
        junior_max = int(r.get("age_junior_max", 21))
        annee = self.maintenant.year
        sortie = []
        for nation in r.get("nations") or ["FRA"]:
            if not re.fullmatch(r"[A-Z]{3}", str(nation)):
                continue
            for numero in range(1, MAX_PAGES + 1):
                page = self._page(nation, numero)
                if not isinstance(page, list):
                    raise SourceIndisponible("ibu : liste inattendue")
                for x in page:
                    if not isinstance(x, dict) or x.get("NAT") != nation:
                        continue
                    m = _ANNEE_DANS_ID.match(str(x.get("IBUId") or ""))
                    age = self.age(m.group(1), annee) if m else None
                    if age is None or not age_min <= age <= age_max:
                        continue  # âge inconnu, enfant ou ancien : pas gardé
                    genre = GENRES.get(x.get("GenderId"))
                    nom = nom_propre(x.get("FamilyName"), x.get("GivenName"))
                    if genre and nom:
                        sortie.append({"sport": "ski", "nom": nom, "nation": nation, "genre": genre,
                                       "categorie": "junior" if age <= junior_max else "senior",
                                       "niveau": "national", "disciplines": ["biathlon"]})
                if len(page) < TAILLE_PAGE:
                    break
        log.info("ibu : %d biathlètes gardés", len(sortie))
        return sortie
