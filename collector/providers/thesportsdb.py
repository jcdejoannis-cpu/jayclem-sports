"""TheSportsDB (gratuit). Clé publique « 3 » par défaut, ou THESPORTSDB_KEY (Patreon).

Sert pour les matchs (foot, hand, hockey, rugby) et pour certaines épreuves
(cyclisme sur route, ski alpin, rallye WRC) : voir « type: epreuve » dans config.yaml.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter
from datetime import timedelta
from pathlib import Path

import yaml

from . import pays
from .base import (Fournisseur, SourceIndisponible, ecart_court, lire_date, podium_et_francais,
                   statut_par_dates)
from .precedent import Precedent

BASE = "https://www.thesportsdb.com/api/v1/json/{cle}/"
SPORT_TSDB = {"foot": "Soccer", "hand": "Handball", "hockey": "Ice Hockey", "rugby": "Rugby",
              "cyclisme_route": "Cycling", "ski_alpin": "Skiing", "rallye": "Motorsport", "f1": "Motorsport",
              "moto": "Motorsport", "motocross": "Motorsport"}
# La clé gratuite bloque 120 s au-delà de 13 pages par minute (mesuré le 25/12/2026) : ce qui est fini et déjà publié n'est
# jamais redemandé (« mémoire »), et le rattrapage est étalé sur plusieurs collectes.
MAX_PILOTES = 12  # fiches de pilotes absents de pilotes.yaml lues par collecte (nationalité), chacune une seule fois
MAX_JOURS = 15  # moto : jours de course passés relus par collecte (la clé gratuite ne liste que les 15 premières courses et la dernière)
JOURS_DEFINITIF = 4  # un résultat plus ancien ne change plus (déclassements compris)
PILOTES = Path(__file__).resolve().parent.parent / "pilotes.yaml"
MAX_RESULTATS_PAR_COMPETITION = 40  # nombre max de requêtes « résultats » par compétition et par collecte

# Discipline de ski déduite du nom de l'épreuve (l'ordre compte : « géant » avant « slalom »).
_DISCIPLINES_SKI = [("geant", "geant"), ("giant", "geant"), ("super g", "super_g"), ("super-g", "super_g"),
                    ("downhill", "descente"), ("descente", "descente"), ("combin", "combine"),
                    ("parallel", "parallele"), ("slalom", "slalom")]
# Sports mécaniques : TheSportsDB liste aussi les séances (« Monte-Carlo SS14 », « Thailand Practice », « Buriram Test 1 »).
_MECANIQUES = {"rallye", "moto", "motocross"}
_SEANCE = re.compile(r"(?<![a-z0-9])(ss ?\d+|shakedown|practice|qualif\w*|test|sprint|warm ?up)(?![a-z0-9])")

_FEMMES = re.compile(r"(?<![a-z])(women|womens|ladies|dames|femmes|feminin\w*)(?![a-z])")
_MIXTE = re.compile(r"(?<![a-z])(mixed|mixte)(?![a-z])")
_HOMMES = re.compile(r"(?<![a-z])(men|mens|hommes|masculin\w*)(?![a-z])")


def _simple(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower().replace("'", ""))
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def est_sprint(nom: str | None) -> bool:
    """Course Sprint du samedi (« France Sprint Race »), mais pas ses qualifications (« Sprint Qualifying »)."""
    n = _simple(nom or "")
    return bool(re.search(r"(?<![a-z])sprint(?![a-z])", n)) and not _SEANCE.search(n.replace("sprint", " "))


def genre_epreuve(nom: str | None, defaut: str) -> str:
    n = _simple(nom or "")
    if _MIXTE.search(n):
        return "mixte"
    if _FEMMES.search(n):
        return "femmes"
    if _HOMMES.search(n):
        return "hommes"
    return defaut


def discipline_ski(nom: str | None, defaut: str) -> str:
    n = _simple(nom or "")
    for mot, discipline in _DISCIPLINES_SKI:
        if mot in n:
            return discipline
    return defaut

STATUTS_TERMINES = {"match finished", "ft", "aet", "pen", "aot", "ap", "finished", "after over time", "after penalties"}
STATUTS_REPORTES = {"postponed", "post", "pst"}
STATUTS_ANNULES = {"cancelled", "canceled", "canc", "abandoned", "abd"}
STATUTS_EN_COURS = {"1h", "2h", "ht", "live", "p1", "p2", "p3", "ot", "in progress"}


def statut_depuis(ev: dict) -> str:
    s = (ev.get("strStatus") or "").strip().lower()
    if (ev.get("strPostponed") or "").lower() == "yes" or s in STATUTS_REPORTES:
        return "reporte"
    if s in STATUTS_ANNULES:
        return "annule"
    if s in STATUTS_EN_COURS:
        return "en_cours"
    if s in STATUTS_TERMINES:
        return "termine"
    if ev.get("intHomeScore") not in (None, "") and ev.get("intAwayScore") not in (None, ""):
        return "termine"
    return "a_venir"


def debut_depuis(ev: dict) -> str | None:
    ts = ev.get("strTimestamp")
    if ts:
        return ts if ("+" in ts[10:] or ts.endswith("Z")) else ts + "+00:00"
    if ev.get("dateEvent"):
        heure = (ev.get("strTime") or "00:00:00")[:8]
        return f"{ev['dateEvent']}T{heure}+00:00"
    return None


def saisons(maintenant, annuelle: bool = False) -> list[str]:
    """Saisons à lire.

    - à cheval sur deux ans (foot, hand…) : en cours et précédente, ex. ['2026-2027', '2025-2026'] ;
    - annuelles (cyclisme, WRC…) : année en cours, suivante, et précédente au premier semestre."""
    if annuelle:
        annees = [maintenant.year, maintenant.year + 1] + ([maintenant.year - 1] if maintenant.month < 7 else [])
        return [str(a) for a in annees]
    debut = maintenant.year if maintenant.month >= 7 else maintenant.year - 1
    return [f"{debut}-{debut + 1}", f"{debut - 1}-{debut}"]


def nom_pour_journal(valeur) -> str:
    """Nom venu de la source, réduit à des caractères sûrs pour le journal (lettres, chiffres, ponctuation simple)."""
    if not isinstance(valeur, str):
        return ""
    propre = "".join(c for c in valeur if c.isalnum() or c in " -'.&()")
    return propre.strip()[:60]


class TheSportsDB(Fournisseur):
    nom = "thesportsdb"
    delai = 6.5  # mesuré le 25/12/2026 : la clé gratuite bloque 120 s au-delà de 13 nouvelles pages par minute ; à 6,5 s, jamais

    def __init__(self, *args, fixtures: dict | None = None, precedent: str | Path | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.base = BASE.format(cle=self.cle("THESPORTSDB_KEY") or "123")  # clé gratuite publique (documentation officielle)
        self.fixtures = fixtures or {}
        self._ligues: dict[str, str] = {}
        self._publie = Precedent(precedent)  # la publication d'avant (revalidée par build.py)
        connus = yaml.safe_load(PILOTES.read_text(encoding="utf-8"))["pilotes"] if PILOTES.is_file() else {}
        self._nations: dict[str, str | None] = {str(i): nation for i, (_, nation) in connus.items()}  # pilote -> nation
        self._nation_du_nom: dict[str, str] = {_simple(nom): nation for nom, nation in connus.values()}
        self._fiches_lues = self._jours_demandes = 0
        self.jours_de_course: dict[str, set[str]] = {}  # rempli par build.py : championnat -> jours de course de nos calendriers
        self._noms: dict[str, list[str]] = {}  # noms des ligues lues, pour le journal

    def _get(self, endpoint: str, params: dict) -> dict:
        if self.hors_ligne:
            cle = endpoint + "?" + "&".join(f"{k}={v}" for k, v in sorted(params.items()))
            if cle not in self.fixtures:
                raise SourceIndisponible(f"{self.nom} : pas de fixture pour {cle}")
            return self.fixtures[cle]
        return self.get_json(self.base + endpoint, params=params) or {}

    def id_ligue(self, competition: dict) -> str:
        """Retrouve l'identifiant TheSportsDB d'une ligue à partir de son nom."""
        if competition.get("thesportsdb_id"):
            return str(competition["thesportsdb_id"])
        sport = SPORT_TSDB[competition["sport"]]
        # Ligues nationales : recherche par pays (France par défaut) ; compétitions
        # internationales (Six Nations, WorldTour, WRC…) : thesportsdb_pays: null.
        pays_tsdb = competition.get("thesportsdb_pays", "France")
        params = {"s": sport, **({"c": pays_tsdb} if pays_tsdb else {})}
        recherche = f"{sport}|{pays_tsdb}"
        if recherche not in self._ligues:
            data = self._get("search_all_leagues.php", params)
            noms = []
            for lig in data.get("countries") or data.get("countrys") or data.get("leagues") or []:
                if isinstance(lig, dict):
                    self._ligues[f"{sport}|{(lig.get('strLeague') or '').lower()}"] = str(lig.get("idLeague"))
                    noms.append(nom_pour_journal(lig.get("strLeague")))
            self._ligues[recherche] = "charge"
            self._noms[recherche] = [n for n in noms if n]
        cle = f"{sport}|{competition['thesportsdb_nom'].lower()}"
        if cle not in self._ligues:
            # Les noms réellement publiés aident à corriger config.yaml (texte nettoyé, journal seulement).
            connus = " ; ".join(self._noms.get(recherche, [])[:25]) or "aucune"
            raise SourceIndisponible(f"{self.nom} : ligue introuvable « {competition['thesportsdb_nom']} » "
                                     f"({sport}, {pays_tsdb or 'international'}) — ligues connues : {connus}")
        return self._ligues[cle]

    def evenements(self, competition: dict, jours_a_venir: int, jours_resultats: int) -> list[dict]:
        if not competition.get("thesportsdb_nom") and not competition.get("thesportsdb_id"):
            return []
        memoire = self._memoire(competition)
        evenements = self._evenements_bruts(competition, memoire)
        if competition.get("type") == "epreuve":
            evenements += self._jours_manquants(competition, evenements, jours_resultats, memoire)
            lus = self._epreuves(competition, evenements, jours_resultats, memoire)
        else:
            lus = self._matchs(competition, evenements)
        deja = {e["id"] for e in lus}
        return lus + [e for ident, e in memoire.items() if ident not in deja]

    def _memoire(self, competition: dict) -> dict[str, dict]:
        """Épreuves et matchs finis, déjà publiés et complets, par identifiant : inutile de les redemander à la source.
        Seulement là où les listes de la source sont coupées : moto, et compétitions lues tour par tour."""
        if competition["sport"] != "moto" and not competition.get("thesportsdb_tours"):
            return {}
        limite = (self.maintenant - timedelta(days=JOURS_DEFINITIF)).strftime("%Y-%m-%d")
        return {e["id"]: dict(e) for e in self._publie._charger(competition["sport"])
                if e.get("competition_id") == competition["id"] and str(e.get("id")).startswith("tsdb:") and e.get("statut") == "termine"
                and str(e.get("debut")) < limite and (e.get("type") == "match" or self._podium_sur(e.get("resultat")))}

    def _podium_sur(self, resultat) -> bool:
        """Podium complet, avec une nation pour chacun, et la même que dans pilotes.yaml (avant le 25/12/2026, c'était celle de la course)."""
        lignes = (resultat.get("podium") or []) + (resultat.get("classement") or []) if isinstance(resultat, dict) else []
        return len(lignes) >= 3 and all(isinstance(x, dict) and x.get("nation") and
                                        self._nation_du_nom.get(_simple(str(x.get("nom"))), x["nation"]) == x["nation"] for x in lignes)

    def _evenements_bruts(self, competition: dict, memoire: dict) -> list[dict]:
        id_ligue = self.id_ligue(competition)
        evenements = []
        # Saison complète (en cours + précédente) pour aller aussi loin que possible
        # dans le futur et couvrir 6 mois de résultats ; puis les listes « prochains » /
        # « derniers », plus fraîches. Une requête en échec n'annule pas les autres.
        lues = saisons(self.maintenant, competition.get("thesportsdb_saison") == "annuelle")
        tours = competition.get("thesportsdb_tours") or []
        # Lue tour par tour : les listes générales, coupées, n'apportent rien de plus et mélangeraient les qualifications avec le tournoi.
        requetes = [] if tours else [("eventsseason.php", {"id": id_ligue, "s": sz}) for sz in lues]
        requetes += [] if tours else [("eventsnextleague.php", {"id": id_ligue}), ("eventspastleague.php", {"id": id_ligue})]
        echecs = 0
        for endpoint, params in requetes:
            try:
                data = self._get(endpoint, params)
            except SourceIndisponible:
                echecs += 1
                continue
            evenements += data.get("events") or []
        # Dernier match publié vieux de plus de 10 jours : le tournoi est fini et déjà en mémoire, on ne relit pas ses tours.
        # Tour 0 (amicaux, qualifications) : étalé sur l'année, jamais fini.
        fini = 0 not in tours and max((e["debut"][:10] for e in memoire.values()), default="9") < (self.maintenant - timedelta(days=10)).strftime("%Y-%m-%d")
        for saison in lues if not fini else []:
            for tour in tours:
                requetes.append(("eventsround.php", tour))
                try:
                    lot = self._get("eventsround.php", {"id": id_ligue, "r": str(tour), "s": saison}).get("events") or []
                except SourceIndisponible:
                    echecs += 1
                    continue
                evenements += lot
                if not lot and tour == tours[0]:  # pas d'édition cette année-là : une seule question posée
                    break
        if requetes and echecs == len(requetes) and not evenements:
            raise SourceIndisponible(f"{self.nom} : aucune réponse pour {competition['nom']}")
        uniques, vus = [], set()
        for ev in evenements:
            if isinstance(ev, dict) and ev.get("idEvent") not in vus:
                vus.add(ev.get("idEvent"))
                uniques.append(ev)
        return uniques

    def _jours_manquants(self, competition: dict, deja: list[dict], jours_resultats: int, memoire: dict) -> list[dict]:
        """Courses passées de nos calendriers que les listes de la source ne donnent plus : demandées jour par jour, sinon leur
        podium disparaîtrait de l'appli."""
        plancher = (self.maintenant - timedelta(days=jours_resultats)).strftime("%Y-%m-%d")
        connus = {(debut_depuis(e) or "")[:10] for e in deja if not _SEANCE.search(_simple(str(e.get("strEvent")))) or est_sprint(str(e.get("strEvent")))}
        connus |= {e["debut"][:10] for e in memoire.values()}
        jours = sorted((j for j in self.jours_de_course.get(competition["id"], ()) if plancher <= j <= self.maintenant.strftime("%Y-%m-%d")
                        and j not in connus), reverse=True)
        trouves, echecs = [], 0
        for jour in jours:
            if self._jours_demandes >= MAX_JOURS:
                break  # la suite à la prochaine collecte
            self._jours_demandes += 1
            try:
                trouves += [e for e in self._get("eventsday.php", {"d": jour, "l": self.id_ligue(competition)}).get("events") or [] if isinstance(e, dict)]
            except SourceIndisponible:
                echecs += 1
                if echecs == 3:  # source en panne : inutile d'insister
                    break
        return trouves

    def _nation(self, id_pilote) -> str | None:
        """Nationalité d'un pilote, lue sur sa fiche. Le pays donné avec un résultat est celui de la COURSE, pas du pilote."""
        cle = str(id_pilote or "")
        if not re.fullmatch(r"\d{1,12}", cle):
            return None
        if cle not in self._nations and self._fiches_lues < MAX_PILOTES:
            self._fiches_lues += 1
            try:
                fiches = self._get("lookupplayer.php", {"id": cle}).get("players") or [{}]
                self._nations[cle] = pays.code(fiches[0].get("strNationality"))
            except (SourceIndisponible, AttributeError):
                self._nations[cle] = None
        return self._nations.get(cle)

    def _epreuves(self, competition: dict, evenements: list[dict], jours_resultats: int, memoire: dict) -> list[dict]:
        resultat, requetes_resultats = [], 0
        for ev in sorted(evenements, key=lambda e: debut_depuis(e) or "", reverse=True):
            debut_iso = debut_depuis(ev)
            debut = lire_date(debut_iso)
            nom = ev.get("strEvent")
            if (competition["sport"] in _MECANIQUES and _SEANCE.search(_simple(str(nom)))
                    and not (competition["id"] == "motogp" and est_sprint(str(nom)))):  # le Sprint de MotoGP a son podium et ses points
                continue  # une ligne par week-end : une séance prendrait la place du Grand Prix ou du rallye
            statut = statut_depuis(ev) if ev.get("strStatus") or ev.get("strPostponed") == "yes" else None
            statut = statut or statut_par_dates(debut, None, self.maintenant)
            classement = None
            recent = debut and (self.maintenant - debut).days <= jours_resultats
            if f"tsdb:{ev.get('idEvent')}" in memoire:
                classement = memoire[f"tsdb:{ev.get('idEvent')}"]["resultat"]
            elif (statut == "termine" and recent and requetes_resultats < MAX_RESULTATS_PAR_COMPETITION):
                requetes_resultats += 1
                classement = self._resultat(ev.get("idEvent"))
            discipline = competition["discipline"]
            if competition["sport"] == "ski_alpin":
                discipline = discipline_ski(nom, discipline)
            resultat.append({
                "id": f"tsdb:{ev.get('idEvent')}",
                "type": "epreuve",
                "sport": competition["sport"],
                "genre": genre_epreuve(nom, competition.get("genre", "hommes")),
                "competition": competition["nom"],
                "competition_id": competition["id"],
                "nom": nom,
                "discipline": discipline,
                "categorie": competition["categorie"],
                "debut": debut_iso,
                "fin": None,
                "ville": ev.get("strCity") or None,
                "pays": pays.code(ev.get("strCountry")),
                "statut": statut,
                "etapes": [],
                "resultat": classement,
                "tv": [],
                "source": self.nom,
            })
        return resultat

    def _resultat(self, id_event) -> dict | None:
        """Podium + Français d'une épreuve terminée (eventresults.php). Échec -> pas de résultat."""
        try:
            data = self._get("eventresults.php", {"id": id_event})
        except SourceIndisponible:
            return None
        lignes = []
        for r in (data or {}).get("results") or []:
            if not isinstance(r, dict):
                continue
            try:
                rang = int(str(r.get("intPosition")).strip())
            except ValueError:
                continue
            lignes.append({"rang": rang, "nom": r.get("strPlayer"),
                           "nation": self._nation(r.get("idPlayer")),
                           "ecart": ecart_court(r.get("strResult"))})
        return podium_et_francais(lignes)

    def _matchs(self, competition: dict, evenements: list[dict]) -> list[dict]:
        def equipe(nom):
            if competition.get("selections") and isinstance(nom, str):  # « Wales Rugby », « France Handball Women » -> « Pays de Galles », « France »
                return pays.nom_selection(re.sub(r"(?i)(?: (?:rugby|handball|ice hockey|women))+$", "", nom))
            return nom

        if competition.get("thesportsdb_france_seulement"):
            evenements = [e for e in evenements if "France" in (equipe(e.get("strHomeTeam")), equipe(e.get("strAwayTeam")))]
            # Avant le tirage des horaires, la source met tous les matchs à la même heure : une équipe ne joue pas deux fois à la fois.
            fois = Counter(debut_depuis(e) for e in evenements)
            evenements = [e for e in evenements if fois[debut_depuis(e)] == 1]

        resultat = []
        for ev in evenements:
            resultat.append({
                "id": f"tsdb:{ev.get('idEvent')}",
                "type": "match",
                "sport": competition["sport"],
                "niveau": "pro",
                "genre": competition.get("genre", "hommes"),
                "competition": competition["nom"],
                "competition_id": competition["id"],
                "debut": debut_depuis(ev),
                "domicile": equipe(ev.get("strHomeTeam")),
                "exterieur": equipe(ev.get("strAwayTeam")),
                "ville_domicile": None,
                "ville_exterieur": None,
                "lieu": ev.get("strVenue"),
                "statut": statut_depuis(ev),
                "score_domicile": ev.get("intHomeScore"),
                "score_exterieur": ev.get("intAwayScore"),
                "tv": [],
                "source": self.nom,
            })
        return resultat
