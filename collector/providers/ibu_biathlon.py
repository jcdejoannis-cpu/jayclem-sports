"""Biathlon via biathlonresults.com, l'API JSON publique de l'IBU (Union internationale de biathlon).

Attention : cette API n'est pas documentée officiellement et peut changer. Si elle casse,
la collecte continue sans elle (alerte « source indisponible »).

Chaque course (sprint, poursuite, relais…) devient une épreuve. Les étapes de Coupe du monde
et les Mondiaux sont rangés dans la bonne compétition d'après la description de l'étape.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .athletes_commun import nom_propre
from .athletes_uci import nom_uci
from .base import Fournisseur, SourceIndisponible, ecart_court, lire_date, podium_et_francais, statut_par_dates, tableau_general
from .pays import nom_equipe_nationale

BASE = "https://biathlonresults.com/modules/sportapi/api/"
MAX_RESULTATS = 60  # requêtes « résultats » au plus par collecte

DISCIPLINES = {  # DisciplineId IBU -> (discipline, nom affiché)
    "SP": ("biathlon_sprint", "Sprint"),
    "PU": ("biathlon_poursuite", "Poursuite"),
    "IN": ("biathlon_individuel", "Individuel"),
    "SI": ("biathlon_individuel_court", "Individuel court"),
    "MS": ("biathlon_mass_start", "Mass start"),
    "RL": ("biathlon_relais", "Relais"),
    "SR": ("biathlon_simple_mixte", "Relais simple mixte"),
}
CLASSEMENTS = (("Femmes", "SWTS"), ("Hommes", "SMTS"))  # « World Cup Total Score »
GENRES = {"SW": ("femmes", "femmes"), "SM": ("hommes", "hommes"), "MX": ("mixte", "mixte")}


def saison_ibu(annee_debut: int) -> str:
    """2026 -> "2627" (saison 2026-2027)."""
    return f"{annee_debut % 100:02d}{(annee_debut + 1) % 100:02d}"


def competition_de(evenement: dict) -> str:
    texte = f"{evenement.get('Description') or ''} {evenement.get('ShortDescription') or ''}".lower()
    if "olympic" in texte:
        return "jo"
    if "world championship" in texte:
        return "mondiaux"
    return "coupe_du_monde"


def nom_lisible(nom):
    """L'IBU écrit les noms de famille en capitales (« Camille ROUSSEL ») : on les remet en minuscules
    accentuées (« Camille Roussel »), en gardant les traits d'union et les particules."""
    if not isinstance(nom, str):
        return nom
    def mot(m: str) -> str:
        if len(m) > 1 and m.isupper():
            return "-".join(p[:1] + p[1:].lower() for p in m.split("-"))
        return m
    return " ".join(mot(m) for m in nom.split(" "))


def nom_ibu(ligne: dict):
    """Nom affiché « Prénom Nom », écrit comme dans la liste des athlètes (sinon un biathlète suivi n'a aucun résultat).

    L'IBU donne FamilyName / GivenName ; à défaut, Name est « SIMON Julia » (résultats) ou « Julia SIMON »."""
    famille, prenom = ligne.get("FamilyName"), ligne.get("GivenName")
    if isinstance(famille, str) and isinstance(prenom, str) and famille.strip() and prenom.strip():
        return nom_propre(famille, prenom)
    brut = ligne.get("Name") or ligne.get("ShortName")
    if not isinstance(brut, str):
        return brut
    mots = brut.split()
    if len(mots) > 1 and mots[0].isupper() and len(mots[0]) > 1 and not mots[-1].isupper():
        return nom_uci(brut)  # « SIMON Julia » -> « Julia Simon »
    return nom_lisible(brut)


class IBUBiathlon(Fournisseur):
    nom = "ibu"

    def __init__(self, *args, fixtures: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}
        self._courses: list[tuple[dict, dict]] | None = None  # (étape, course), chargées une fois
        self._resultats: dict[str, dict | None] = {}
        self._echec = False

    def _get(self, endpoint: str, params: dict):
        if self.hors_ligne:
            cle = "ibu:" + endpoint + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
            if cle not in self.fixtures:
                raise SourceIndisponible(f"{self.nom} : pas de fixture pour {cle}")
            return self.fixtures[cle]
        return self.get_json(BASE + endpoint, params=params)

    def _saisons(self, jours_resultats: int) -> list[str]:
        debut = self.maintenant.year if self.maintenant.month >= 7 else self.maintenant.year - 1
        saisons = [saison_ibu(debut)]
        # La saison précédente (finie fin mars) n'est utile que si la fenêtre de résultats y remonte.
        if self.maintenant - timedelta(days=jours_resultats) < datetime(debut, 4, 1, tzinfo=timezone.utc):
            saisons.append(saison_ibu(debut - 1))
        return saisons

    def _charger(self, jours_resultats: int) -> list[tuple[dict, dict]]:
        if self._courses is not None:
            if not self._courses and self._echec:
                raise SourceIndisponible(f"{self.nom} : calendrier indisponible")
            return self._courses
        self._echec = False
        courses, echecs, saisons, cause = [], 0, self._saisons(jours_resultats), ""
        for saison in saisons:
            try:
                etapes = self._get("Events", {"SeasonId": saison, "Level": 1})
            except SourceIndisponible as exc:
                echecs += 1
                cause = str(exc)
                continue
            for etape in etapes if isinstance(etapes, list) else []:
                if not isinstance(etape, dict) or not etape.get("EventId"):
                    continue
                try:
                    liste = self._get("Competitions", {"EventId": etape["EventId"]})
                except SourceIndisponible:
                    continue
                courses += [(etape, c) for c in liste if isinstance(c, dict)] if isinstance(liste, list) else []
        self._echec = echecs == len(saisons)
        self._courses = courses  # gardé même vide : une panne n'est tentée qu'une fois par collecte
        if echecs == len(saisons):
            raise SourceIndisponible(f"{self.nom} : calendrier indisponible — {cause}")
        return courses

    def _resultat(self, race_id: str) -> dict | None:
        if race_id in self._resultats:
            return self._resultats[race_id]
        if len(self._resultats) >= MAX_RESULTATS:
            return None
        try:
            data = self._get("Results", {"RaceId": race_id})
        except SourceIndisponible:
            self._resultats[race_id] = None
            return None
        lignes = []
        brutes = [r for r in ((data or {}).get("Results") or [] if isinstance(data, dict) else []) if isinstance(r, dict)]
        relais = any(r.get("IsTeam") is True for r in brutes)
        if relais:
            brutes = [r for r in brutes if r.get("IsTeam") is True]  # relais : une ligne par nation, pas une par relayeur
        for r in brutes:
            if not isinstance(r, dict):
                continue
            try:
                rang = int(str(r.get("Rank")).strip())
            except ValueError:
                continue  # abandon, non-partant…
            nat = r.get("Nat") if isinstance(r.get("Nat"), str) and len(r.get("Nat")) == 3 else None
            nom = nom_ibu(r)
            lignes.append({"rang": rang, "nom": nom_equipe_nationale(nom) if relais and isinstance(nom, str) else nom, "nation": nat,
                           "ecart": ecart_court(r.get("TotalTime") if rang == 1 else r.get("Behind"))})
        self._resultats[race_id] = podium_et_francais(lignes)
        return self._resultats[race_id]

    def classements(self, competition: dict) -> dict | None:
        """Classement général de la Coupe du monde, femmes et hommes, de la saison en cours (rien avant la première course)."""
        if competition.get("source") != "ibu" or competition.get("categorie") != "coupe_du_monde":
            return None
        debut = self.maintenant.year if self.maintenant.month >= 7 else self.maintenant.year - 1
        tableaux = []
        for titre, code in CLASSEMENTS:
            page = self._get("CupResults", {"CupId": f"BT{saison_ibu(debut)}SWRLCP__{code}"})
            lignes = page.get("Rows") if isinstance(page, dict) else None
            if lignes is not None and not isinstance(lignes, list):
                raise SourceIndisponible(f"{self.nom} : classement inattendu")
            propres = []
            for r in lignes or []:
                r = r if isinstance(r, dict) else {}
                rang, points = str(r.get("Rank") or ""), str(r.get("Score") or "")
                propres.append({"rang": int(rang) if rang.isdigit() else None, "nom": nom_ibu(r), "nation": r.get("Nat"),
                                "points": int(points) if points.isdigit() else None})
            tableaux.append(tableau_general(titre, propres, self.nom))
        tableaux = [t for t in tableaux if t]
        return {"competition_id": competition["id"], "saison": f"{debut}-{(debut + 1) % 100:02d}", "tableaux": tableaux} if tableaux else None

    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        if competition.get("source") != "ibu":
            return []
        epreuves = []
        for etape, course in self._charger(jours_resultats):
            if competition_de(etape) != competition.get("categorie"):
                continue
            discipline, libelle = DISCIPLINES.get(course.get("DisciplineId"), ("biathlon", "Course"))
            genre, libelle_genre = GENRES.get(course.get("catId"), (None, ""))
            if genre is None:
                continue  # catégorie inconnue (juniors…) : ignorée
            if discipline == "biathlon_relais" and genre == "mixte":
                discipline, libelle = "biathlon_relais_mixte", "Relais mixte"
            debut = lire_date(course.get("StartTime"))
            statut = statut_par_dates(debut, debut and debut + timedelta(hours=3), self.maintenant)
            if (course.get("StatusText") or "").lower().startswith(("cancel", "annul")):
                statut = "annule"
            resultat = None
            if statut == "termine" and debut and (self.maintenant - debut).days <= jours_resultats:
                resultat = self._resultat(str(course.get("RaceId")))
            epreuves.append({
                "id": f"ibu:{course.get('RaceId')}".lower(),
                "type": "epreuve",
                "sport": competition["sport"],
                "genre": genre,
                "competition": competition["nom"],
                "competition_id": competition["id"],
                "nom": libelle if libelle_genre in libelle.lower() else f"{libelle} {libelle_genre}".strip(),
                "discipline": discipline,
                "categorie": competition["categorie"],
                "debut": course.get("StartTime"),
                "fin": None,
                "ville": etape.get("Organizer") or etape.get("ShortDescription"),
                "pays": etape.get("Nat"),
                "statut": statut,
                "etapes": [],
                "resultat": resultat,
                "tv": [],
                "source": self.nom,
            })
        return epreuves
