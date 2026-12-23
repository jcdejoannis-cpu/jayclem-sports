"""Formule 1 via l'API Jolpica (api.jolpi.ca), gratuite, ouverte et sans clé.

Elle reprend le format de l'ancienne API Ergast : calendrier avec l'horaire de chaque séance,
résultats et classements pilotes / constructeurs.
Chaque Grand Prix devient une épreuve ; ses séances (essais, sprint, qualifications, course)
deviennent ses « étapes ».
Calendrier de l'an prochain pas encore chez Jolpica : il est lu chez ESPN (sans résultat), jusqu'à ce que Jolpica le publie.
"""
from __future__ import annotations

import logging

from . import pays
from .base import Fournisseur, SourceIndisponible, ecart_court, lire_date, podium_et_francais, statut_par_dates

log = logging.getLogger("collecteur")

BASE = "https://api.jolpi.ca/ergast/f1/"
PAGE = 100  # taille de page maximale acceptée par l'API

SEANCES = [  # (clé Jolpica, nom affiché), dans l'ordre du week-end
    ("FirstPractice", "Essais libres 1"),
    ("SecondPractice", "Essais libres 2"),
    ("ThirdPractice", "Essais libres 3"),
    ("SprintQualifying", "Qualifications sprint"),
    ("SprintShootout", "Qualifications sprint"),
    ("Sprint", "Sprint"),
    ("Qualifying", "Qualifications"),
]


ESPN = "https://site.api.espn.com/apis/site/v2/sports/racing/f1/scoreboard"
SEANCES_ESPN = {"FP1": "Essais libres 1", "FP2": "Essais libres 2", "FP3": "Essais libres 3", "SS": "Qualifications sprint",
                "SR": "Sprint", "Qual": "Qualifications", "Race": "Course"}
VILLES_ESPN = {"Florida": "Miami", "Nevada": "Las Vegas"}  # ESPN donne l'État au lieu de la ville


def _horaire(bloc: dict | None) -> str | None:
    if not isinstance(bloc, dict) or not bloc.get("date"):
        return None
    heure = (bloc.get("time") or "00:00:00Z").rstrip("Z")
    return f"{bloc['date']}T{heure}+00:00"


def _pilote(d: dict | None) -> str | None:
    d = d or {}
    nom = f"{d.get('givenName') or ''} {d.get('familyName') or ''}".strip()
    return nom or None


# « Monaco Grand Prix » -> « Grand Prix de Monaco ». Nom inconnu : gardé tel quel.
_GP_FR = {
    "australian": "d'Australie", "chinese": "de Chine", "japanese": "du Japon", "bahrain": "de Bahreïn",
    "saudi arabian": "d'Arabie saoudite", "miami": "de Miami", "emilia romagna": "d'Émilie-Romagne",
    "monaco": "de Monaco", "spanish": "d'Espagne", "barcelona-catalunya": "de Barcelone", "canadian": "du Canada",
    "austrian": "d'Autriche", "british": "de Grande-Bretagne", "belgian": "de Belgique", "hungarian": "de Hongrie",
    "dutch": "des Pays-Bas", "italian": "d'Italie", "azerbaijan": "d'Azerbaïdjan", "singapore": "de Singapour",
    "united states": "des États-Unis", "mexico city": "de Mexico", "são paulo": "de São Paulo", "sao paulo": "de São Paulo",
    "las vegas": "de Las Vegas", "qatar": "du Qatar", "abu dhabi": "d'Abou Dhabi", "french": "de France",
    "portuguese": "du Portugal", "turkish": "de Turquie", "madrid": "de Madrid", "russian": "de Russie",
}


def nom_grand_prix(nom):
    if not isinstance(nom, str) or not nom.endswith(" Grand Prix"):
        return nom
    fr = _GP_FR.get(nom[: -len(" Grand Prix")].strip().lower())
    return f"Grand Prix {fr}" if fr else nom


def sans_sponsor(nom):
    """« MSC Cruises Portuguese Grand Prix » -> « Portuguese Grand Prix ». Grand Prix inconnu : inchangé."""
    if not isinstance(nom, str) or not nom.endswith(" Grand Prix"):
        return nom
    debut = " " + nom[: -len(" Grand Prix")].lower()
    trouve = max((g for g in _GP_FR if debut.endswith(" " + g)), key=len, default=None)
    return f"{trouve} Grand Prix" if trouve else nom


class JolpicaF1(Fournisseur):
    nom = "jolpica"

    def __init__(self, *args, fixtures: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}
        self._dernier_classement: dict | None = None

    def _get(self, chemin: str, params: dict | None = None) -> dict:
        if self.hors_ligne:
            cle = "jolpica:" + chemin + ("?" + "&".join(f"{k}={v}" for k, v in sorted(params.items())) if params else "")
            if cle not in self.fixtures:
                raise SourceIndisponible(f"{self.nom} : pas de fixture pour {cle}")
            return self.fixtures[cle]
        data = self.get_json(BASE + chemin, params=params)
        if not isinstance(data, dict) or not isinstance(data.get("MRData"), dict):
            raise SourceIndisponible(f"{self.nom} : réponse inattendue")
        return data

    def _saisons(self, jours_resultats: int) -> list[int]:
        """Années couvertes : de la plus ancienne utile (6 mois de résultats) à l'an prochain."""
        from datetime import timedelta
        debut = (self.maintenant - timedelta(days=jours_resultats)).year
        return list(range(debut, self.maintenant.year + 2))

    def _resultats(self, annee: int) -> dict[str, list[dict]]:
        """Résultats de course de toute une saison, par numéro de manche (lecture page par page)."""
        par_manche: dict[str, list[dict]] = {}
        offset = 0
        while True:
            data = self._get(f"{annee}/results.json", {"limit": PAGE, "offset": offset})
            mr = data.get("MRData") or {}
            for course in (mr.get("RaceTable") or {}).get("Races") or []:
                if isinstance(course, dict):
                    par_manche.setdefault(str(course.get("round")), []).extend(
                        r for r in course.get("Results") or [] if isinstance(r, dict))
            try:
                total = int(mr.get("total") or 0)
            except ValueError:
                total = 0
            offset += PAGE
            if offset >= total or offset >= 2000:
                return par_manche

    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        if competition.get("source") != "jolpica":
            return []
        epreuves, echecs, annees, manquantes = [], 0, self._saisons(jours_resultats), []
        for annee in annees:
            try:
                calendrier = self._get(f"{annee}.json")
            except SourceIndisponible:
                echecs += 1  # ex. calendrier de l'an prochain pas encore publié
                manquantes.append(annee)
                continue
            courses = ((calendrier.get("MRData") or {}).get("RaceTable") or {}).get("Races") or []
            if not courses:
                manquantes.append(annee)
            resultats = {}
            if any(lire_date(_horaire(c)) and lire_date(_horaire(c)) < self.maintenant
                   for c in courses if isinstance(c, dict)):
                try:
                    resultats = self._resultats(annee)
                except SourceIndisponible:
                    resultats = {}
            for c in courses:
                if isinstance(c, dict):
                    epreuves.append(self._epreuve(competition, c, resultats.get(str(c.get("round")), [])))
        if echecs == len(annees):
            raise SourceIndisponible(f"{self.nom} : aucun calendrier disponible")
        for annee in manquantes:  # Jolpica répond, mais n'a pas cette année
            epreuves += self._calendrier_espn(competition, annee)
        return epreuves

    def _calendrier_espn(self, competition: dict, annee: int) -> list[dict]:
        if annee < self.maintenant.year:
            return []
        try:
            if self.hors_ligne:
                data = self.fixtures.get(f"espn:racing/f1:{annee}")
            else:
                data = self.get_json(ESPN, params={"dates": str(annee), "limit": "100"})
        except SourceIndisponible as exc:
            log.info("%s", exc)
            return []
        epreuves = []
        for ev in (data.get("events") or []) if isinstance(data, dict) else []:
            if not isinstance(ev, dict):
                continue
            seances = [(c.get("date"), SEANCES_ESPN.get((c.get("type") or {}).get("abbreviation")))
                       for c in ev.get("competitions") or [] if isinstance(c, dict) and isinstance(c.get("type"), dict)]
            seances = sorted((s for s in seances if s[1] and lire_date(s[0])), key=lambda s: lire_date(s[0]))
            course = next((d for d, n in seances if n == "Course"), None)
            if not course:
                continue
            adresse = (ev.get("circuit") or {}).get("address") if isinstance(ev.get("circuit"), dict) else None
            adresse = adresse if isinstance(adresse, dict) else {}
            debut, fin = lire_date(seances[0][0]), lire_date(course)
            etat = ((ev.get("status") or {}).get("type") or {}) if isinstance(ev.get("status"), dict) else {}
            annule = isinstance(etat, dict) and str(etat.get("name")).startswith("STATUS_CANCEL")
            epreuves.append({
                "id": f"f1:espn-{ev.get('id')}", "type": "epreuve", "sport": "f1", "genre": "mixte",
                "competition": competition["nom"], "competition_id": competition["id"],
                "nom": nom_grand_prix(sans_sponsor(ev.get("name"))), "discipline": "grand_prix", "categorie": "championnat",
                "debut": seances[0][0], "fin": course,
                "ville": VILLES_ESPN.get(str(adresse.get("city")), adresse.get("city")), "pays": pays.code(adresse.get("country")),
                "statut": "annule" if annule else statut_par_dates(debut, fin.replace(hour=23, minute=59), self.maintenant),
                "etapes": [{"numero": i, "date": d, "nom": n} for i, (d, n) in enumerate(seances, 1)],
                "resultat": None, "tv": [], "source": "espn",
            })
        return epreuves

    def _epreuve(self, competition: dict, c: dict, resultats: list[dict]) -> dict:
        circuit = c.get("Circuit") or {}
        lieu = circuit.get("Location") or {}
        course = _horaire(c)
        etapes = []
        for cle, nom in SEANCES:
            h = _horaire(c.get(cle))
            if h:
                etapes.append({"numero": len(etapes) + 1, "date": h, "nom": nom})
        if course:
            etapes.append({"numero": len(etapes) + 1, "date": course, "nom": "Course"})
        debut = etapes[0]["date"] if etapes else course
        d_debut, d_fin = lire_date(debut), lire_date(course)
        statut = statut_par_dates(d_debut, d_fin and d_fin.replace(hour=23, minute=59), self.maintenant)
        lignes = []
        for r in resultats:
            try:
                rang = int(r.get("position"))
            except (TypeError, ValueError):
                continue
            pilote = r.get("Driver") or {}
            ecart = (r.get("Time") or {}).get("time") if isinstance(r.get("Time"), dict) else None
            lignes.append({"rang": rang, "nom": _pilote(pilote), "nation": pays.code(pilote.get("nationality")),
                           "ecart": ecart_court(ecart if rang > 1 else None)})
        return {
            "id": f"f1:{c.get('season')}-{c.get('round')}",
            "type": "epreuve",
            "sport": "f1",
            "genre": "mixte",
            "competition": competition["nom"],
            "competition_id": competition["id"],
            "nom": nom_grand_prix(c.get("raceName")),
            "discipline": "grand_prix",
            "categorie": "championnat",
            "debut": debut,
            "fin": course,
            "ville": lieu.get("locality"),
            "pays": pays.code(lieu.get("country")),
            "statut": "termine" if lignes else statut,
            "etapes": etapes,
            "resultat": podium_et_francais(lignes),
            "tv": [],
            "source": self.nom,
        }

    def classements(self, competition: dict) -> dict | None:
        if competition.get("source") != "jolpica":
            return None
        try:
            pilotes = self._get("current/driverStandings.json")
            equipes = self._get("current/constructorStandings.json")
        except SourceIndisponible:
            return None

        def liste(data, cle):
            tables = ((data.get("MRData") or {}).get("StandingsTable") or {}).get("StandingsLists") or []
            return (tables[0] if tables and isinstance(tables[0], dict) else {}), cle

        table_p, _ = liste(pilotes, "DriverStandings")
        table_e, _ = liste(equipes, "ConstructorStandings")
        lignes_p = [{
            "rang": l.get("position"), "nom": _pilote(l.get("Driver")),
            "nation": pays.code((l.get("Driver") or {}).get("nationality")),
            "equipe": ((l.get("Constructors") or [{}])[-1] or {}).get("name"), "points": l.get("points"),
        } for l in table_p.get("DriverStandings") or [] if isinstance(l, dict) and str(l.get("position", "")).isdigit()]
        lignes_e = [{
            "rang": l.get("position"), "nom": (l.get("Constructor") or {}).get("name"),
            "nation": pays.code((l.get("Constructor") or {}).get("nationality")), "points": l.get("points"),
        } for l in table_e.get("ConstructorStandings") or []
            if isinstance(l, dict) and str(l.get("position", "")).isdigit()]
        return {
            "competition_id": competition["id"],
            "saison": str(table_p.get("season") or table_e.get("season") or ""),
            "tableaux": [{"titre": "Pilotes", "lignes": lignes_p}, {"titre": "Constructeurs", "lignes": lignes_e}],
        }
