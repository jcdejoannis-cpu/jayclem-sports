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
BASE_CENTRALE = "https://sports.core.api.espn.com/v2/sports/"
JOURS_NOMS = 180  # matchs lus pour connaître les noms des équipes (les mêmes que pour le calendrier)
# Statistiques lues pour un classement : nom au foot, nom au rugby.
STATS_CLASSEMENT = (("rank", "rank"), ("points", "points"), ("wins", "gamesWon"), ("ties", "gamesDrawn"), ("losses", "gamesLost"))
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


def titre_groupe(nom) -> str:
    """« Group A1 » -> « Groupe A1 », « Pool 2 » -> « Poule 2 », « League A, Group 2 » -> « Ligue A, groupe 2 »."""
    m = re.fullmatch(r"(?:League ([A-D]), )?(Group|Pool) (\w{1,3})", str(nom or ""))
    if m:
        groupe = {"Group": "Groupe", "Pool": "Poule"}[m.group(2)] + " " + m.group(3)
        return f"Ligue {m.group(1)}, {groupe.lower()}" if m.group(1) else groupe
    return "Phase de ligue" if nom == "League Phase" else "Saison régulière"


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
        self._bruts_cache: dict[tuple[str, int], list[dict]] = {}

    def _annees(self, jours_resultats: int) -> list[int]:
        """Années civiles couvrant les résultats récents et la suite de la saison."""
        from datetime import timedelta
        debut = (self.maintenant - timedelta(days=jours_resultats)).year
        return list(range(debut, self.maintenant.year + 2))

    def _bruts(self, chemin: str, jours_resultats: int) -> list[dict]:
        if self.hors_ligne:
            data = self.fixtures.get(f"espn:{chemin}")
            return [e for e in (data or {}).get("events") or [] if isinstance(e, dict)] if isinstance(data, dict) else []
        if (chemin, jours_resultats) in self._bruts_cache:
            return self._bruts_cache[(chemin, jours_resultats)]
        evenements = []
        for annee in self._annees(jours_resultats):
            data = self.get_json(f"{BASE}{chemin}/scoreboard", params={"dates": str(annee), "limit": str(LIMITE)})
            if not isinstance(data, dict) or not isinstance(data.get("events", []), list):
                raise SourceIndisponible(f"{self.nom} : réponse inattendue")
            lot = [e for e in data.get("events") or [] if isinstance(e, dict)]
            if len(lot) >= LIMITE:
                log.warning("%s : %s %s tronqué à %d matchs", self.nom, chemin, annee, LIMITE)
            evenements += lot
        self._bruts_cache[(chemin, jours_resultats)] = evenements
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

    # --- Classements ----------------------------------------------------------
    def _saison_en_cours(self, saison: str) -> str | None:
        """« 2026-27 UEFA… » -> « 2026-27 », « 2027 » -> « 2027 » si c'est la saison en cours, sinon None.
        ESPN renvoie parfois une saison ancienne (Top 14 : 2022-23, Coupe du monde de rugby : 2023)."""
        annee = self.maintenant.year
        m = re.match(r"(\d{4})-(\d{2})\b", saison)
        if m:  # saison de juillet à juin
            return m.group(0) if int(m.group(1)) == (annee if self.maintenant.month >= 7 else annee - 1) else None
        m = re.match(r"\d{4}\b", saison)
        return m.group(0) if m and int(m.group(0)) in (annee, annee + 1) else None

    def _lignes(self, competition: dict, entrees: list) -> list[dict]:
        """Lignes d'un tableau : [(équipe ESPN, statistiques)] -> format de l'appli. Vide si personne n'a encore joué."""
        lignes = []
        for equipe, stats in entrees:
            nom = nom_equipe(competition["sport"], equipe)
            if competition.get("selections") or competition.get("espn_france_seulement"):
                nom = pays.nom_selection(nom or "")
            stats = {x.get("name"): x.get("value") for x in stats or [] if isinstance(x, dict)}
            nombres = [stats.get(cle) if stats.get(cle) is not None else stats.get(autre) for cle, autre in STATS_CLASSEMENT]
            if not nom or not all(isinstance(x, (int, float)) for x in nombres):
                return []  # une ligne illisible : pas de classement plutôt qu'un classement à trous
            rang, points, v, n, d = nombres
            lignes.append({"rang": int(rang), "nom": nom, "nation": None, "equipe": f"{int(v)} V · {int(n)} N · {int(d)} D",
                           "joues": int(v + n + d), "points": points})
        lignes.sort(key=lambda l: l["rang"])
        return lignes if any(l["joues"] for l in lignes) else []

    def _classement_central(self, competition: dict) -> dict | None:
        """Top 14 : l'adresse habituelle est restée en 2022-23 ; le classement de la saison est sur l'autre API d'ESPN.
        Elle donne des numéros d'équipe : les noms viennent des matchs déjà lus."""
        chemin = competition["espn"]
        fin = self.maintenant.year + (self.maintenant.month >= 7)  # ESPN nomme la saison 2026-27 « 2027 »
        ligue = chemin.replace("/", "/leagues/", 1)
        data = (self.fixtures.get(f"espn:{chemin}:classement-central") if self.hors_ligne
                else self.get_json(f"{BASE_CENTRALE}{ligue}/seasons/{fin}/types/1/groups/1/standings/0"))
        entrees = data.get("standings") if isinstance(data, dict) else None
        if not isinstance(entrees, list):
            return None
        noms, joues = {}, {}
        for ev in self._bruts(chemin, JOURS_NOMS):
            comp = (ev.get("competitions") or [{}])[0]
            compte = statut_depuis(ev) == "termine" and str(ev.get("date")) >= f"{fin - 1}-07"  # match joué cette saison
            for c in (comp.get("competitors") or []) if isinstance(comp, dict) else []:
                equipe = c.get("team") if isinstance(c, dict) else None
                if isinstance(equipe, dict) and equipe.get("id"):
                    noms[str(equipe["id"])] = equipe
                    nom = nom_equipe(competition["sport"], equipe)
                    joues[nom] = joues.get(nom, 0) + compte
        paires = []
        for e in entrees:
            m = re.search(r"/teams/(\d{1,12})", str((e.get("team") or {}).get("$ref"))) if isinstance(e, dict) and isinstance(e.get("team"), dict) else None
            bilan = (e.get("records") or [{}])[0] if m else None
            if not m or m.group(1) not in noms or not isinstance(bilan, dict):
                raise SourceIndisponible(f"{self.nom} : classement de {chemin} illisible (équipe inconnue)")  # jamais un classement à trous
            paires.append((noms[m.group(1)], bilan.get("stats")))
        lignes = self._lignes(competition, paires)
        if not lignes:
            return None
        # Vu le 24/12/2026 : ce classement est juste, mais il lui manquait la dernière journée. L'appli l'écrit. Plus de la moitié
        # des équipes doivent avoir joué depuis : les matchs de phase finale (6 équipes sur 14) ne comptent pas comme un retard.
        en_retard = sum(joues.get(l["nom"], 0) > l["joues"] for l in lignes) * 2 > len(lignes)
        return {"competition_id": competition["id"], "saison": f"{fin - 1}-{fin % 100:02d}", "en_retard": en_retard,
                "tableaux": [{"titre": "Saison régulière", "lignes": lignes}]}

    def classements(self, competition: dict) -> dict | None:
        """Classement de la saison en cours (foot, rugby) : un tableau par poule ; pour une équipe de France, sa poule seulement."""
        chemin = competition.get("espn")
        if not chemin:
            return None
        if competition.get("espn_classement") == "central":
            return self._classement_central(competition)
        data = (self.fixtures.get(f"espn:{chemin}:classement") if self.hors_ligne
                else self.get_json(f"{BASE_CLASSEMENT}{chemin}/standings"))
        groupes = [g for g in (data.get("children") if isinstance(data, dict) else None) or [] if isinstance(g, dict)]
        saison, tableaux = None, []
        for groupe in groupes:
            standings = groupe.get("standings")
            if not isinstance(standings, dict) or not isinstance(standings.get("entries"), list):
                continue
            nom_saison = str(standings.get("seasonDisplayName") or "")
            saison = self._saison_en_cours(nom_saison)
            if not saison:
                log.warning("%s : classement de %s ignoré (saison « %s » n'est pas la saison en cours)", self.nom, chemin, nom_saison)
                return None
            lignes = self._lignes(competition, [(e.get("team"), e.get("stats")) for e in standings["entries"] if isinstance(e, dict)])
            if lignes and (not competition.get("espn_france_seulement") or any(l["nom"] == "France" for l in lignes)):
                tableaux.append({"titre": titre_groupe(groupe.get("name")), "lignes": lignes})
        return {"competition_id": competition["id"], "saison": saison, "tableaux": tableaux} if tableaux else None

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
