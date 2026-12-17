"""football-data.org (gratuit avec une clé : variable FOOTBALL_DATA_KEY). Source principale de la Ligue 1.

Offre gratuite : saison complète (calendrier, heures, résultats), 10 requêtes par minute ; une seule requête par
compétition. Quand cette source répond, elle est « complète » : build.py ne demande plus la compétition à TheSportsDB
(qui, avec sa clé gratuite, n'en donne que quelques matchs). Sans clé ou en panne, TheSportsDB reprend la main.
"""
from __future__ import annotations

import logging
from datetime import timedelta

from .base import Fournisseur, SourceIndisponible

log = logging.getLogger("collecteur")

BASE = "https://api.football-data.org/v4/"
STATUTS = {
    "SCHEDULED": "a_venir", "TIMED": "a_venir", "IN_PLAY": "en_cours", "PAUSED": "en_cours",
    "FINISHED": "termine", "AWARDED": "termine", "POSTPONED": "reporte", "SUSPENDED": "reporte",
    "CANCELLED": "annule",
}


# Noms courts de football-data ramenés aux noms déjà utilisés par TheSportsDB, pour garder les mêmes fiches équipe.
# (relevé sur les vraies données du 17/12/2026 ; un nom absent de la table est gardé tel quel)
NOMS = {"PSG": "Paris Saint-Germain", "Olympique Lyon": "Lyon", "RC Lens": "Lens", "Stade Rennais": "Rennes",
        "Angers SCO": "Angers"}


def nom_equipe(equipe) -> str | None:
    if not isinstance(equipe, dict):
        return None
    nom = equipe.get("shortName") or equipe.get("name")
    return NOMS.get(nom, nom)


class FootballData(Fournisseur):
    nom = "football_data"
    complet = True   # saison entière : les sources suivantes sautent la compétition
    delai = 6.5      # offre gratuite : 10 requêtes par minute au plus

    def __init__(self, *args, fixtures: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}

    def evenements(self, competition: dict, jours_a_venir: int, jours_resultats: int) -> list[dict]:
        code = competition.get("football_data_code")
        if not code:
            return []
        if self.hors_ligne:
            data = self.fixtures.get(f"football_data:{code}")
            if data is None:
                return []
        else:
            cle = self.cle("FOOTBALL_DATA_KEY")
            if not cle:
                # Source facultative : sans clé, on s'en passe, mais on le dit une fois dans le journal.
                if not getattr(self, "_absence_signalee", False):
                    self._absence_signalee = True
                    log.warning("%s : pas de clé (secret GitHub FOOTBALL_DATA_KEY absent ou vide) — "
                                "la Ligue 1 vient de TheSportsDB", self.nom)
                return []
            aujourd_hui = self.maintenant.date()
            fin = aujourd_hui + timedelta(days=jours_a_venir if jours_a_venir else 365)
            try:
                data = self.get_json(
                    f"{BASE}competitions/{code}/matches",
                    params={"dateFrom": str(aujourd_hui - timedelta(days=jours_resultats)),
                            "dateTo": str(fin)},
                    headers={"X-Auth-Token": cle},
                )
            except SourceIndisponible as exc:
                # Le message ne contient que l'hôte et le code HTTP, jamais la clé.
                if " 401" in str(exc) or " 403" in str(exc):
                    raise SourceIndisponible(f"{self.nom} : clé refusée ({exc}) — vérifier le secret FOOTBALL_DATA_KEY") from None
                raise
        if not isinstance(data, dict):
            raise SourceIndisponible(f"{self.nom} : réponse inattendue")
        resultat = []
        for m in data.get("matches") or []:
            if not isinstance(m, dict):
                continue
            plein = ((m.get("score") or {}).get("fullTime") or {})
            resultat.append({
                "id": f"fd:{m.get('id')}",
                "type": "match",
                "sport": "foot",
                "niveau": "pro",
                "genre": competition.get("genre", "hommes"),
                "competition": competition["nom"],
                "competition_id": competition["id"],
                "debut": m.get("utcDate"),
                "domicile": nom_equipe(m.get("homeTeam")),
                "exterieur": nom_equipe(m.get("awayTeam")),
                "ville_domicile": None,
                "ville_exterieur": None,
                "lieu": m.get("venue"),
                "statut": STATUTS.get(m.get("status"), "a_venir"),
                "score_domicile": plein.get("home"),
                "score_exterieur": plein.get("away"),
                "tv": [],
                "source": self.nom,
            })
        return resultat
