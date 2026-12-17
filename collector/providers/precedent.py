"""Filet de sécurité : reprendre les événements de la collecte précédente quand une compétition n'a rien pu fournir.

Le robot (GitHub Actions) télécharge, avant chaque collecte, les fichiers déjà publiés (`data/sports/<sport>.json`) dans
un dossier local. Si, pour une compétition, au moins une source est en panne et qu'aucune autre ne fournit de matchs,
build.py reprend ceux de la publication précédente, plutôt que de laisser la compétition vide jusqu'à la prochaine collecte.

Sécurité : ces fichiers viennent de notre propre site, mais ils sont traités comme toute donnée externe : chacun repasse
par validate.evenement() dans build.py, taille limitée, et rien d'autre que les événements n'est lu.
"""
from __future__ import annotations

import json
import logging
from pathlib import Path

from .base import Fournisseur

log = logging.getLogger("collecteur")
TAILLE_MAX = 5_000_000  # octets par fichier : au-delà, le fichier est ignoré


class Precedent(Fournisseur):
    nom = "precedent"

    def __init__(self, dossier: str | Path | None = None, **kwargs):
        super().__init__(hors_ligne=True, **kwargs)
        self.dossier = Path(dossier) if dossier else None
        self.a_reprendre: set[str] = set()   # rempli par build.py : compétitions sans aucune donnée cette fois
        self._par_sport: dict[str, list[dict]] = {}

    def _charger(self, sport: str) -> list[dict]:
        if sport not in self._par_sport:
            evenements = []
            fichier = self.dossier / "sports" / f"{sport}.json" if self.dossier else None
            if fichier and fichier.is_file() and fichier.stat().st_size <= TAILLE_MAX:
                try:
                    data = json.loads(fichier.read_text(encoding="utf-8"))
                    evenements = [e for e in (data.get("evenements") or []) if isinstance(e, dict)]
                except (ValueError, OSError, AttributeError):
                    log.warning("precedent : fichier %s illisible, ignoré", fichier.name)
            self._par_sport[sport] = evenements
        return self._par_sport[sport]

    def evenements(self, competition: dict, jours_a_venir, jours_resultats) -> list[dict]:
        if competition["id"] not in self.a_reprendre:
            return []
        repris = [dict(e) for e in self._charger(competition["sport"]) if e.get("competition_id") == competition["id"]]
        if repris:
            log.warning("precedent/%s : source en panne, %d événements repris de la collecte précédente",
                        competition["id"], len(repris))
        return repris
