"""football-data.org (gratuit avec une clé : variable FOOTBALL_DATA_KEY). Complément pour la Ligue 1."""
from __future__ import annotations

from datetime import timedelta

from .base import Fournisseur, SourceIndisponible

BASE = "https://api.football-data.org/v4/"
STATUTS = {
    "SCHEDULED": "a_venir", "TIMED": "a_venir", "IN_PLAY": "en_cours", "PAUSED": "en_cours",
    "FINISHED": "termine", "AWARDED": "termine", "POSTPONED": "reporte", "SUSPENDED": "reporte",
    "CANCELLED": "annule",
}


class FootballData(Fournisseur):
    nom = "football_data"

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
                return []  # source facultative : sans clé, on s'en passe
            aujourd_hui = self.maintenant.date()
            fin = aujourd_hui + timedelta(days=jours_a_venir if jours_a_venir else 365)
            data = self.get_json(
                f"{BASE}competitions/{code}/matches",
                params={"dateFrom": str(aujourd_hui - timedelta(days=jours_resultats)),
                        "dateTo": str(fin)},
                headers={"X-Auth-Token": cle},
            )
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
                "domicile": (m.get("homeTeam") or {}).get("shortName") or (m.get("homeTeam") or {}).get("name"),
                "exterieur": (m.get("awayTeam") or {}).get("shortName") or (m.get("awayTeam") or {}).get("name"),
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
