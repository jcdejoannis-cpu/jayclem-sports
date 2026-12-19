"""Cyclistes : classements officiels de l'UCI (DataRide, dataride.uci.ch, gratuit, sans clé).

Ce sont les adresses JSON qu'utilise le site de l'UCI pour afficher ses classements :
    GET  /iframe/GetDisciplineSeasons/?disciplineId=10        saisons (route = 10, cyclocross = 3, VTT = 7)
    POST /iframe/ObjectRankings/                              un classement, page par page (take / skip)
Les classements lus (World Ranking hommes et femmes, juniors…) sont réglés dans config.yaml (athletes: uci:).
On garde tous les Français classés et les étrangers jusqu'au rang `rang_international`.
La date de naissance, l'âge et le numéro UCI que donne la source ne sortent jamais d'ici.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timezone

from .athletes_commun import SourceAthletes, nom_propre
from .base import SourceIndisponible

log = logging.getLogger("collecteur")

BASE = "https://dataride.uci.ch/iframe/"
PAGE = 500
MAX_PAGES = 20  # 10 000 coureurs au plus par classement
_DATE_NET = re.compile(r"/Date\((-?\d+)\)/")
_NOM_UCI = re.compile(r"^(.*?[A-ZÀ-ÖØ-ÞĀ-Ž'’\-]{2,}(?:\s+[A-ZÀ-ÖØ-ÞĀ-Ž'’\-]{2,})*)\s+(\S.*)$")
GENRES = {"hommes", "femmes"}
SPORT_DISCIPLINE = {"route": "cyclisme_route", "cyclocross": "cyclocross", "xco": "vtt", "xcc": "vtt"}


def date_net(valeur) -> datetime | None:
    m = _DATE_NET.match(str(valeur or ""))
    return datetime.fromtimestamp(int(m.group(1)) / 1000, tz=timezone.utc) if m else None


def nom_uci(brut) -> str | None:
    """« POGAČAR Tadej » ou « VAN DER POEL Mathieu » -> « Tadej Pogačar », « Mathieu Van Der Poel »."""
    s = " ".join(str(brut or "").split())
    m = _NOM_UCI.match(s)
    return nom_propre(m.group(1), m.group(2)) if m else (s or None)


class AthletesUCI(SourceAthletes):
    nom = "uci"
    cle_config = "uci"
    delai = 1.0

    def _saison(self, discipline: int) -> int:
        if self.hors_ligne:
            saisons = self._fixture(f"saisons-{discipline}")
        else:
            saisons = self.get_json(BASE + "GetDisciplineSeasons/", params={"disciplineId": discipline})
        if not isinstance(saisons, list):
            raise SourceIndisponible("uci : liste des saisons inattendue")
        for s in saisons:  # la saison en cours (dates de début et de fin), sinon la plus récente
            if isinstance(s, dict) and (date_net(s.get("StartDate")) or self.maintenant) <= self.maintenant <= (
                    date_net(s.get("EndDate")) or self.maintenant):
                return int(s["Id"])
        ids = [int(s["Id"]) for s in saisons if isinstance(s, dict) and str(s.get("Id", "")).isdigit()]
        if not ids:
            raise SourceIndisponible("uci : aucune saison")
        return max(ids)

    def _page(self, c: dict, saison: int, skip: int) -> dict:
        if self.hors_ligne:
            return self._fixture(f"classement-{c['classement']}-{skip}")
        filtres = {"RaceTypeId": 0, "CategoryId": c["categorie_uci"], "SeasonId": saison, "MomentId": 0}
        donnees = {"rankingId": c["classement"], "disciplineId": c["discipline_uci"], "rankingTypeId": 1,
                   "take": PAGE, "skip": skip, "page": skip // PAGE + 1, "pageSize": PAGE}
        for i, (champ, valeur) in enumerate(filtres.items()):
            donnees[f"filter[filters][{i}][field]"] = champ
            donnees[f"filter[filters][{i}][value]"] = valeur
        return self.post_json(BASE + "ObjectRankings/", donnees)

    def _classement(self, c: dict, saison: int) -> list[dict]:
        lignes, skip = [], 0
        for _ in range(MAX_PAGES):
            page = self._page(c, saison, skip)
            data = page.get("data") if isinstance(page, dict) else None
            if not isinstance(data, list):
                raise SourceIndisponible("uci : classement inattendu")
            lignes += [x for x in data if isinstance(x, dict)]
            skip += PAGE
            try:
                total = int(page.get("total") or 0)
            except (TypeError, ValueError):
                total = 0
            if not data or skip >= total:
                break
        return lignes

    def athletes(self, reglages: dict) -> list[dict]:
        r = reglages.get("uci") or {}
        seuil = int(r.get("rang_international", 200))
        sortie, saisons, echecs = [], {}, 0
        classements = r.get("classements") or []
        for c in classements:
            disciplines = c.get("disciplines") or [c.get("discipline")]
            sport = SPORT_DISCIPLINE.get(disciplines[0])
            if c.get("genre") not in GENRES or not sport:
                continue
            try:
                d = int(c["discipline_uci"])
                if d not in saisons:
                    saisons[d] = self._saison(d)
                lignes = self._classement(c, saisons[d])
            except SourceIndisponible as exc:
                log.warning("%s", exc)
                echecs += 1
                continue
            for x in lignes:
                nation = str(x.get("NationName") or "").strip()
                try:
                    rang = int(x.get("Rank") or 0)
                except (TypeError, ValueError):
                    continue
                international = 0 < rang <= seuil
                if nation != "FRA" and not international:
                    continue
                nom = nom_uci(x.get("IndividualFullName") or x.get("DisplayName"))
                if not nom:
                    continue
                sortie.append({"sport": sport, "nom": nom, "nation": nation, "genre": c["genre"],
                               "categorie": c.get("categorie", "senior"),
                               "niveau": "international" if international else "national",
                               "disciplines": list(disciplines)})
        if classements and echecs == len(classements):
            raise SourceIndisponible("uci : aucun classement disponible")
        log.info("uci : %d lignes de classement gardées", len(sortie))
        return sortie
