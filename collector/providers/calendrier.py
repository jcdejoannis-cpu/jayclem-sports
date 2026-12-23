"""Calendriers de référence saisis à la main (collector/calendriers/<sport>.yaml).

Filet de sécurité : ils donnent les grandes épreuves de la saison (Monuments, Grands Tours,
Mondiaux…) même si une source en ligne est en panne. Ce fournisseur passe en DERNIER :
si une source en ligne a déjà donné la même épreuve, la version en ligne est gardée.
Une date non encore officielle est marquée « date_a_confirmer: true » ; l'appli l'affiche.
Une entrée peut viser une compétition (competition_id) ou plusieurs (competitions: [motogp, moto2, moto3]) :
elle donne alors une épreuve par compétition (chaque catégorie a sa course et son podium).
« seulement_si_absente: true » : entrée ignorée si une autre source a déjà donné cette compétition pour la même année.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from .base import Fournisseur, lire_date, statut_par_dates

DOSSIER = Path(__file__).resolve().parent.parent / "calendriers"


def _slug(s: str) -> str:
    import re
    import unicodedata
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:36] or "x"


class Calendrier(Fournisseur):
    nom = "calendrier"

    def __init__(self, *args, dossier: Path = DOSSIER, **kwargs):
        super().__init__(*args, **kwargs)
        self.deja: set[tuple[str, str]] = set()  # rempli par build.py : (compétition, année) déjà fournies
        self.entrees: list[dict] = []
        for fichier in sorted(dossier.glob("*.yaml")):
            with open(fichier, encoding="utf-8") as f:
                contenu = yaml.safe_load(f) or {}
            self.entrees += [e for e in contenu.get("epreuves") or [] if isinstance(e, dict)]

    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        epreuves = []
        for e in self.entrees:
            plusieurs = competition["id"] in (e.get("competitions") or [])
            if e.get("competition_id") != competition["id"] and not plusieurs:
                continue
            debut, fin = str(e.get("debut") or ""), str(e.get("fin") or "") or None
            if e.get("seulement_si_absente") and (competition["id"], debut[:4]) in self.deja:
                continue
            d_debut = lire_date(debut)
            d_fin = lire_date(fin) if fin else None
            statut = statut_par_dates(d_debut, d_fin and d_fin.replace(hour=23, minute=59), self.maintenant)
            etapes = [dict(x, date=str(x.get("date"))) if isinstance(x, dict) else x for x in e.get("etapes") or []]
            epreuves.append({
                "id": f"cal:{_slug(e.get('nom'))}:{debut[:10].replace('-', '')}" + (f":{competition['id']}" if plusieurs else ""),
                "type": "epreuve",
                "sport": competition["sport"],
                "genre": e.get("genre") or competition.get("genre"),
                "competition": competition["nom"],
                "competition_id": competition["id"],
                "nom": e.get("nom"),
                "discipline": e.get("discipline") or competition.get("discipline"),
                "categorie": e.get("categorie") or competition.get("categorie"),
                "debut": debut,
                "fin": fin,
                "date_confirmee": not e.get("date_a_confirmer", False),
                "ville": e.get("ville"),
                "pays": e.get("pays"),
                "statut": statut,
                "etapes": etapes,
                "resultat": None,
                "tv": [],
                "source": self.nom,
            })
        return epreuves
