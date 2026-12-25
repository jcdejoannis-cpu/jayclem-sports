"""Calendriers de référence saisis à la main (collector/calendriers/<sport>.yaml).

Filet de sécurité : ils donnent les grandes épreuves de la saison (Monuments, Grands Tours,
Mondiaux…) même si une source en ligne est en panne. Ce fournisseur passe en DERNIER :
si une source en ligne a déjà donné la même épreuve, la version en ligne est gardée.
Une date non encore officielle est marquée « date_a_confirmer: true » ; l'appli l'affiche.
Une entrée peut viser une compétition (competition_id) ou plusieurs (competitions: [motogp, moto2, moto3]) :
elle donne alors une épreuve par compétition (chaque catégorie a sa course et son podium).
« alias: [thailand] » : mots anglais qui reconnaissent la course dans une source en ligne (sports mécaniques, voir habiller).
« heures: {motogp: "15:00"} » et « fuseau: Asia/Bangkok » : départ de chaque catégorie, à l'heure du lieu. « sprint » (MotoGP) : course
du samedi, la veille ; elle donne une épreuve de plus, « Grand Prix de France · Sprint ».
« seulement_si_absente: true » : entrée ignorée si une autre source a déjà donné cette compétition pour la même année.
"""
from __future__ import annotations

import re
from datetime import timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from .base import Fournisseur, heure_utc, lire_date, statut_par_dates
from .thesportsdb import _simple, est_sprint

DOSSIER = Path(__file__).resolve().parent.parent / "calendriers"
SPRINT = " · Sprint"


def _slug(s: str) -> str:
    import unicodedata
    s = unicodedata.normalize("NFD", (s or "").lower())
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:36] or "x"


def _depart(x: dict, course: str) -> tuple[str, str | None]:
    """Jour et heure de départ en UTC d'une course (« motogp », « moto2 », « sprint »…) ; heure None si elle n'est pas connue."""
    jour = str(x["debut"])[:10]
    if course == "sprint":  # la veille du Grand Prix
        jour = (lire_date(jour) - timedelta(days=1)).strftime("%Y-%m-%d")
    heure = (x.get("heures") or {}).get(course)
    if not heure:
        return jour, None
    heures, minutes = str(heure).split(":")
    return jour, heure_utc(jour, int(heures), int(minutes), ZoneInfo(x["fuseau"]))


class Calendrier(Fournisseur):
    nom = "calendrier"

    def __init__(self, *args, dossier: Path = DOSSIER, **kwargs):
        super().__init__(*args, **kwargs)
        self.deja: set[tuple[str, str]] = set()  # rempli par build.py : (compétition, année) déjà fournies
        self.entrees: list[dict] = []
        self.jours_passes: list[dict] = []  # jours de course d'une saison finie, sans épreuve à afficher
        self.matchs: list[dict] = []  # matchs d'équipes de France vérifiés à la main
        for fichier in sorted(dossier.glob("*.yaml")):
            with open(fichier, encoding="utf-8") as f:
                contenu = yaml.safe_load(f) or {}
            self.entrees += [e for e in contenu.get("epreuves") or [] if isinstance(e, dict)]
            self.jours_passes += contenu.get("jours_passes") or []
            self.matchs += [m for m in contenu.get("matchs") or [] if isinstance(m, dict)]

    def jours_de_course(self, competition_id: str) -> set[str]:
        """Jours des courses d'un championnat, Sprints compris (« 2027-05-15 », « 2027-05-16 »)."""
        dimanches = {str(x["debut"])[:10] for x in self.entrees if competition_id in (x.get("competitions") or [])}
        dimanches |= {j for x in self.jours_passes if competition_id in x["competitions"] for j in x["jours"]}
        return dimanches | {_depart({"debut": j}, "sprint")[0] for j in dimanches if competition_id == "motogp"}

    def _entree(self, e: dict) -> tuple[dict | None, bool]:
        """Entrée du calendrier qui décrit cette course, et si elle vaut pour la même saison : d'abord la même semaine
        (une seule course par championnat et par semaine), sinon un mot du nom (course déplacée, ou autre saison)."""
        quand, nom = lire_date(e["debut"]), f" {_simple(e['nom'])} "
        entrees = [x for x in self.entrees if x.get("alias")
                   and (x.get("competition_id") == e["competition_id"] or e["competition_id"] in (x.get("competitions") or []))]
        for x in entrees:
            if lire_date(str(x["debut"])).isocalendar()[:2] == quand.isocalendar()[:2]:
                return x, True
        for x in entrees:
            if any(re.search(rf"(?<![a-z]){re.escape(_simple(a))}(?![a-z])", nom) for a in x["alias"]):
                return x, str(x["debut"])[:4] == e["debut"][:4]
        return None, False

    def habiller(self, e: dict) -> dict:
        """Course déjà validée, venue d'une source en ligne (« WRC Rally dItalia », sans ville) : nom français et pays d'après
        ce calendrier, et la ville si c'est la même saison (un circuit peut changer d'une année à l'autre). L'identifiant,
        le podium et l'heure (si elle en donne une) restent ceux de la source. Un rallye prend aussi son premier et son dernier jour."""
        x, meme_saison = self._entree(e)
        if not x:
            return e
        sprint = est_sprint(e["nom"])
        e = {**e, "nom": x["nom"] + (SPRINT if sprint else ""), "pays": x["pays"]}
        if not meme_saison:
            return e
        e["ville"] = x.get("ville") or e.get("ville")
        jour, depart = _depart(x, "sprint" if sprint else e["competition_id"])
        if depart and e["debut"] == f"{jour}T00:00:00Z":  # même jour, et la source n'a pas d'heure
            e["debut"] = depart
            if e["statut"] in ("a_venir", "en_cours"):
                e["statut"] = statut_par_dates(lire_date(depart), None, self.maintenant)
        debut, fin = lire_date(str(x["debut"])), lire_date(str(x.get("fin") or ""))
        if fin and debut.isocalendar()[:2] == lire_date(e["debut"]).isocalendar()[:2]:
            e.update(debut=str(x["debut"]), fin=str(x["fin"]), date_confirmee=not x.get("date_a_confirmer", False))
            if e["statut"] not in ("annule", "reporte"):
                e["statut"] = "termine" if e.get("resultat") else statut_par_dates(debut, fin.replace(hour=23, minute=59), self.maintenant)
        return e

    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        if competition.get("type") != "epreuve":
            return self._matchs(competition)
        epreuves = []
        for e in self.entrees:
            plusieurs = competition["id"] in (e.get("competitions") or [])
            if e.get("competition_id") != competition["id"] and not plusieurs:
                continue
            debut, fin = str(e.get("debut") or ""), str(e.get("fin") or "") or None
            if e.get("seulement_si_absente") and (competition["id"], debut[:4]) in self.deja:
                continue
            depart = _depart(e, competition["id"])[1] or debut
            d_debut = lire_date(depart)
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
                "debut": depart,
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
            if competition["id"] == "motogp" and (e.get("heures") or {}).get("sprint"):
                samedi = _depart(e, "sprint")[1]
                epreuves.append({**epreuves[-1], "id": f"{epreuves[-1]['id']}:sprint", "nom": f"{e.get('nom')}{SPRINT}", "debut": samedi,
                                 "statut": statut_par_dates(lire_date(samedi), None, self.maintenant)})
        return epreuves

    def _matchs(self, competition: dict) -> list[dict]:
        """Matchs saisis à la main (« matchs: » dans equipes_de_france.yaml). Avec un score : terminé ; sinon, à venir."""
        matchs = []
        for m in self.matchs:
            if m.get("competition_id") != competition["id"]:
                continue
            score = m.get("score") or [None, None]
            matchs.append({
                "id": f"cal:{_slug(m['domicile'] + '-' + m['exterieur'])}:{str(m['debut'])[:10].replace('-', '')}:{competition['id']}",
                "type": "match", "sport": competition["sport"], "niveau": "pro", "genre": competition.get("genre", "hommes"),
                "competition": competition["nom"], "competition_id": competition["id"], "debut": str(m["debut"]),
                "domicile": m["domicile"], "exterieur": m["exterieur"], "ville_domicile": None, "ville_exterieur": None, "lieu": m.get("lieu"),
                "statut": "termine" if m.get("score") else "a_venir", "score_domicile": score[0], "score_exterieur": score[1],
                "tv": [], "source": self.nom,
            })
        return matchs
