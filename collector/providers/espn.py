"""ESPN (gratuit, sans clé, API non officielle : elle peut changer sans prévenir). Source de secours du foot et du rugby.

Une requête par compétition et par année civile (`scoreboard?dates=AAAA&limit=1000`) donne la saison entière :
calendrier, heures, résultats (vérifié sur les vraies réponses du 17/12/2026 : 288 matchs de Ligue 2 joués en 2026,
171 à venir en 2027). Elle est donc « complète » : quand elle répond, build.py ne demande plus la compétition à
TheSportsDB (souvent en panne avec sa clé gratuite partagée). En panne, TheSportsDB puis la collecte précédente reprennent.

Compétitions lues : champ `espn` de config.yaml (« soccer/fra.2 », « rugby/270559 »…).
Les noms d'équipe d'ESPN sont ramenés à ceux de TheSportsDB (table NOMS), pour garder les mêmes fiches équipe.
Sécurité : réponses traitées comme hostiles (validate.py), taille de chaque champ limitée par la validation.
"""
from __future__ import annotations

import logging
import re

from . import pays
from .base import Fournisseur, SourceIndisponible

log = logging.getLogger("collecteur")

BASE = "https://site.api.espn.com/apis/site/v2/sports/"
BASE_CLASSEMENT = "https://site.api.espn.com/apis/v2/sports/"   # les classements sont sur une autre branche de l'API
LIMITE = 1000  # matchs par requête ; une saison de Ligue 2 en compte environ 300 par année civile

# Noms ESPN -> noms TheSportsDB, par sport (« Lyon » est l'OL au foot, le LOU au rugby).
# Relevé sur les vraies données du 17/12/2026 ; un nom absent de la table est gardé tel quel.
NOMS = {
    "foot": {
        "AJ Auxerre": "Auxerre", "AS Monaco": "Monaco", "Le Havre AC": "Le Havre", "Stade Rennais": "Rennes",
        "Dijon FCO": "Dijon", "Stade Laval": "Laval", "AS Nancy Lorraine": "Nancy Lorraine",
        "Red Star FC 93": "Red Star", "Rodez Aveyron": "Rodez", "SC Amiens": "Amiens",
    },
    "rugby": {
        "Bayonne": "Aviron Bayonnais", "Bordeaux": "Union Bordeaux Bègles", "Bordeaux Begles": "Union Bordeaux Bègles",
        "Clermont Auvergne": "ASM Clermont Auvergne", "LOU Rugby": "Lyon OU", "Lyon": "Lyon OU",
        "La Rochelle": "Stade Rochelais", "Montpellier Herault": "Montpellier Hérault Rugby", "Pau": "Section Paloise",
        "Perpignan": "USA Perpignan", "RC Vannes": "Vannes", "Racing 92": "Racing Métro 92",
        "Stade Francais Paris": "Stade Français Paris", "Toulon": "RC Toulonnais",
    },
}

ANNULES = {"STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_ABANDONED", "STATUS_FORFEIT"}
REPORTES = {"STATUS_POSTPONED", "STATUS_SUSPENDED", "STATUS_DELAYED"}


def statut_depuis(ev: dict) -> str:
    type_ = ((ev.get("status") or {}).get("type") or {}) if isinstance(ev.get("status"), dict) else {}
    nom, etat = type_.get("name"), type_.get("state")
    if nom in ANNULES:
        return "annule"
    if nom in REPORTES:
        return "reporte"
    if etat == "in":
        return "en_cours"
    if etat == "post":
        return "termine" if type_.get("completed") else "reporte"
    return "a_venir"


def _annee_saison(ev: dict) -> int | None:
    saison = ev.get("season")
    annee = saison.get("year") if isinstance(saison, dict) else None
    return annee if isinstance(annee, int) else None


def nom_equipe(sport: str, equipe) -> str | None:
    if not isinstance(equipe, dict):
        return None
    nom = equipe.get("displayName") or equipe.get("name")
    return NOMS.get(sport, {}).get(nom, nom)


def _score(concurrent: dict, statut: str):
    if statut not in ("termine", "en_cours"):
        return None
    score = concurrent.get("score")
    return score.get("value") if isinstance(score, dict) else score


class ESPN(Fournisseur):
    nom = "espn"
    complet = True   # saison entière : les sources suivantes sautent la compétition

    def __init__(self, *args, fixtures: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}
        self._clubs_cache: dict[str, set[str]] = {}

    def _annees(self, jours_resultats: int) -> list[int]:
        """Années civiles couvrant les résultats récents et la suite de la saison."""
        from datetime import timedelta
        debut = (self.maintenant - timedelta(days=jours_resultats)).year
        return list(range(debut, self.maintenant.year + 2))

    def _bruts(self, chemin: str, jours_resultats: int) -> list[dict]:
        if self.hors_ligne:
            data = self.fixtures.get(f"espn:{chemin}")
            return [e for e in (data or {}).get("events") or [] if isinstance(e, dict)] if isinstance(data, dict) else []
        evenements = []
        for annee in self._annees(jours_resultats):
            data = self.get_json(f"{BASE}{chemin}/scoreboard", params={"dates": str(annee), "limit": str(LIMITE)})
            if not isinstance(data, dict) or not isinstance(data.get("events", []), list):
                raise SourceIndisponible(f"{self.nom} : réponse inattendue")
            lot = [e for e in data.get("events") or [] if isinstance(e, dict)]
            if len(lot) >= LIMITE:
                log.warning("%s : %s %s tronqué à %d matchs", self.nom, chemin, annee, LIMITE)
            evenements += lot
        return evenements

    def _clubs(self, chemin: str, jours_resultats: int) -> set[str]:
        """Noms ESPN des équipes d'une compétition de référence (ex. Ligue 1), tirés de ses matchs de la saison."""
        if chemin not in self._clubs_cache:
            noms = set()
            # une année civile mélange deux saisons : on garde la plus récente, sinon les clubs relégués resteraient
            bruts = self._bruts(chemin, jours_resultats)
            derniere = max((a for a in map(_annee_saison, bruts) if a), default=None)
            for ev in bruts:
                if _annee_saison(ev) != derniere:
                    continue
                comp = (ev.get("competitions") or [{}])[0]
                for c in (comp.get("competitors") or []) if isinstance(comp, dict) else []:
                    equipe = c.get("team") if isinstance(c, dict) else None
                    nom = (equipe.get("displayName") or equipe.get("name")) if isinstance(equipe, dict) else None
                    if nom:
                        noms.add(nom)
            self._clubs_cache[chemin] = noms
        return self._clubs_cache[chemin]

    def classements(self, competition: dict) -> dict | None:
        """Classement de la saison en cours (foot). ESPN renvoie parfois une saison ancienne (Top 14 : 2022-23) : on vérifie."""
        chemin = competition.get("espn")
        if not chemin or competition["sport"] != "foot":
            return None
        if self.hors_ligne:
            data = self.fixtures.get(f"espn:{chemin}:classement")
        else:
            data = self.get_json(f"{BASE_CLASSEMENT}{chemin}/standings")
        enfants = data.get("children") if isinstance(data, dict) else None
        groupe = (enfants or [None])[0]
        standings = groupe.get("standings") if isinstance(groupe, dict) else None
        if not isinstance(standings, dict) or not isinstance(standings.get("entries"), list):
            return None
        saison = str(standings.get("seasonDisplayName") or "")
        m = re.match(r"(\d{4})-(\d{2})", saison)
        debut_saison = self.maintenant.year if self.maintenant.month >= 7 else self.maintenant.year - 1  # saison de foot : juillet à juin
        if not m or int(m.group(1)) != debut_saison:
            log.warning("%s : classement de %s ignoré (saison « %s » n'est pas la saison en cours)", self.nom, chemin, saison)
            return None
        lignes = []
        for e in standings["entries"]:
            stats = {x.get("name"): x.get("value") for x in e.get("stats") or [] if isinstance(x, dict)}
            equipe = nom_equipe(competition["sport"], e.get("team"))
            if not equipe or stats.get("rank") is None or stats.get("points") is None:
                continue
            v, n, d = (int(stats.get(k) or 0) for k in ("wins", "ties", "losses"))
            lignes.append({"rang": int(stats["rank"]), "nom": equipe, "nation": None,
                           "equipe": f"{v} V · {n} N · {d} D", "points": stats["points"]})
        lignes.sort(key=lambda l: l["rang"])
        if not lignes:
            return None
        return {"competition_id": competition["id"], "saison": f"{m.group(1)}-{m.group(2)}",
                "tableaux": [{"titre": "Saison régulière", "lignes": lignes}]}

    def evenements(self, competition: dict, jours_a_venir: int, jours_resultats: int) -> list[dict]:
        chemin = competition.get("espn")
        if not chemin:
            return []
        sport = competition["sport"]
        reference = competition.get("seulement_clubs_de_espn")
        clubs = self._clubs(reference, jours_resultats) if reference else None
        if reference and not clubs:
            raise SourceIndisponible(f"{self.nom} : clubs de {reference} introuvables")
        resultat, vus = [], set()
        for ev in self._bruts(chemin, jours_resultats):
            comp = (ev.get("competitions") or [{}])[0]
            if not isinstance(comp, dict):
                continue
            cotes = {c.get("homeAway"): c for c in comp.get("competitors") or [] if isinstance(c, dict)}
            dom, ext = cotes.get("home"), cotes.get("away")
            if not dom or not ext or ev.get("id") in vus:
                continue
            vus.add(ev.get("id"))
            if clubs is not None:  # compétition « réservée » aux clubs d'une division (coupes d'Europe, Coupe de France)
                brut = {(t.get("displayName") or t.get("name")) for t in (dom.get("team"), ext.get("team")) if isinstance(t, dict)}
                if not brut & clubs:
                    continue
            domicile, exterieur = nom_equipe(sport, dom.get("team")), nom_equipe(sport, ext.get("team"))
            if competition.get("espn_france_seulement") and "France" not in (domicile, exterieur):
                continue
            if competition.get("selections") or competition.get("espn_france_seulement"):
                # sélections nationales : noms de pays en français pour tous les matchs (pas « Ireland » et « Irlande »)
                domicile, exterieur = pays.nom_selection(domicile or ""), pays.nom_selection(exterieur or "")
            statut = statut_depuis(ev)
            lieu = comp.get("venue") if isinstance(comp.get("venue"), dict) else {}
            resultat.append({
                "id": f"espn:{ev.get('id')}",
                "type": "match",
                "sport": sport,
                "niveau": "pro",
                "genre": competition.get("genre", "hommes"),
                "competition": competition["nom"],
                "competition_id": competition["id"],
                "debut": ev.get("date"),
                "domicile": domicile,
                "exterieur": exterieur,
                "ville_domicile": None,
                "ville_exterieur": None,
                "lieu": lieu.get("fullName"),
                "statut": statut,
                "score_domicile": _score(dom, statut),
                "score_exterieur": _score(ext, statut),
                "tv": [],
                "source": self.nom,
            })
        return resultat
