"""Filet de sécurité : reprendre les événements de la collecte précédente quand une compétition n'a rien pu fournir.

Le robot (GitHub Actions) télécharge, avant chaque collecte, les fichiers déjà publiés (`data/sports/<sport>.json`) dans
un dossier local. Si, pour une compétition, au moins une source est en panne et qu'aucune autre ne fournit de matchs,
build.py reprend ceux de la publication précédente, plutôt que de laisser la compétition vide jusqu'à la prochaine collecte.
De même quand la source principale (« complète ») refuse et que la source de secours n'a que quelques matchs : les siens, plus
frais, sont gardés et complétés par ceux déjà publiés (vu le 23/12/2026 : 17 matchs de Ligue Magnus au lieu de 264).
Le classement publié la fois d'avant est repris aussi quand sa source est en panne.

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
        self.a_completer: dict[str, int] = {}  # rempli par build.py : compétition -> matchs donnés par la source de secours
        self.en_panne: set[str] = set()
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
        maigre = self.a_completer.get(competition["id"])
        if competition["id"] not in self.a_reprendre and maigre is None:
            return []
        # nos calendriers saisis à la main sont toujours là : reprendre l'ancienne version annulerait une correction
        repris = [dict(e) for e in self._charger(competition["sport"])
                  if e.get("competition_id") == competition["id"] and e.get("source") != "calendrier"]
        if maigre is not None and len(repris) <= maigre:
            return []  # la source de secours en donne au moins autant
        if repris:
            log.warning("precedent/%s : source en panne, %d événements repris de la collecte précédente",
                        competition["id"], len(repris))
        return repris

    def classements(self, competition: dict) -> dict | None:
        """Classement publié la fois d'avant, si une source de cette compétition est en panne (revalidé par build.py)."""
        fichier = self.dossier / "competitions" / f"{competition['id']}.json" if self.dossier else None
        if competition["id"] not in self.en_panne or not fichier or not fichier.is_file() or fichier.stat().st_size > TAILLE_MAX:
            return None
        try:
            data = json.loads(fichier.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            log.warning("precedent : classement %s illisible, ignoré", fichier.name)
            return None
        return data if isinstance(data, dict) and data.get("competition_id") == competition["id"] else None
