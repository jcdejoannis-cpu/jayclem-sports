"""Natation : grands championnats et résultats officiels de World Aquatics (api.worldaquatics.com, sans clé).

    GET /fina/competitions?disciplines=SW&venueDateFrom=…&venueDateTo=…   -> les compétitions (type, ville, dates)
    GET /fina/competitions/<id>/events                                     -> les courses de la compétition
    GET /fina/events/<uuid>                                                -> le résultat d'une course

Choix du propriétaire (23/12/2026) : Mondiaux (50 m et 25 m), Euros et Jeux olympiques seulement ; ni Coupe du monde, ni
juniors, ni maîtres. Bloc `world_aquatics:` d'une compétition dans config.yaml : le nom exact du type chez World Aquatics.

À venir : une seule épreuve par championnat. Une fois les courses nagées : une épreuve par course.
World Aquatics ne publie pas le détail des Euros (« introuvable ») : ces championnats gardent leurs dates, sans résultat.
Seuls le rang, le nom, la nation et le temps sont gardés (ni âge, ni photo, ni identifiant de nageur).
Le site refuse au-delà d'environ 20 requêtes par minute : requêtes espacées, nombre plafonné, et les courses déjà
publiées sur notre site sont reprises de la publication précédente (revalidées par build.py).
"""
from __future__ import annotations

import logging
import re
from datetime import timedelta

from . import pays
from .athletes_commun import nom_propre
from .base import Fournisseur, SourceIndisponible, ecart_court, lire_date, podium_et_francais, statut_par_dates
from .precedent import Precedent

log = logging.getLogger("collecteur")

BASE = "https://api.worldaquatics.com/fina/"
TAILLE_PAGE = 100
MAX_PAGES = 6            # pages de la liste des compétitions
ANNEES_A_VENIR = 3       # jusqu'aux prochains Jeux olympiques
MAX_RESULTATS = 60       # courses lues par collecte (les autres attendront la suivante)

_UUID = re.compile(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")
_NATION = re.compile(r"[A-Z]{3}")
_COURSE = re.compile(r"(?:(?:Men|Women)'s|Mixed) (?:(\d)x)?(\d{2,4})m (Freestyle|Backstroke|Breaststroke|Butterfly|Medley)( Relay)?")
NAGES = {"Freestyle": "nage libre", "Backstroke": "dos", "Breaststroke": "brasse", "Butterfly": "papillon"}
VILLES = {"Beijing": "Pékin"}
GENRES = {"Men": "hommes", "Women": "femmes", "Mixed": "mixte"}


def nom_course(anglais, genre: str) -> str | None:
    """« Women's 4x100m Medley Relay » -> « Relais 4 × 100 m quatre nages femmes ». Inconnu -> None."""
    m = _COURSE.fullmatch(str(anglais or "").replace("’", "'").strip())
    if not m:
        return None
    fois, distance, nage, relais = m.groups()
    if bool(fois) != bool(relais):
        return None
    texte = NAGES.get(nage, "quatre nages")
    return f"Relais {fois} × {distance} m {texte} {genre}" if relais else f"{distance} m {texte} {genre}"


def lignes_course(heats) -> list[dict]:
    """Classement général d'une course : la finale, puis les éliminés des demi-finales et des séries.

    800 et 1500 m : plusieurs séries « au temps » ; le champ Rank y est déjà le rang général."""
    manches = [h for h in heats if isinstance(h, dict)] if isinstance(heats, list) else []

    def resultats(garder) -> list[dict]:
        lignes = [r for h in manches if garder(h) for r in (h.get("Results") or []) if isinstance(r, dict)
                  and isinstance(r.get("Rank"), int) and not isinstance(r.get("Rank"), bool)]
        return sorted(lignes, key=lambda r: r["Rank"])

    groupes = [resultats(lambda h: h.get("PhaseName") == "Finals")]
    if not groupes[0]:
        return []
    groupes += [resultats(lambda h, n=n: h.get("PhaseName") == "Summary" and h.get("Name") == n)
                for n in ("Semifinals Summary", "Heats Summary")]
    sortie, vus, dernier = [], set(), 0
    for groupe in groupes:
        plancher = dernier  # un éliminé des séries ne passe jamais devant un nageur du tour suivant
        for r in groupe:
            nation = r.get("NAT") if isinstance(r.get("NAT"), str) and _NATION.fullmatch(r["NAT"]) else None
            if r.get("LastName"):
                nom = nom_propre(r.get("LastName"), r.get("FirstName"))
            else:  # relais : l'équipe est un pays
                nom = pays.nom_selection(str(r.get("NATName") or nation or ""))
            if not nom or (nom, nation) in vus or r["Rank"] <= plancher:
                continue
            vus.add((nom, nation))
            dernier = max(dernier, r["Rank"])
            sortie.append({"rang": r["Rank"], "nom": nom, "nation": nation, "ecart": ecart_court(r.get("Time"))})
    return sortie


def _date_reelle(valeur):
    """Date World Aquatics (« 0001-01-01 » = pas encore connue -> None)."""
    d = lire_date(valeur)
    return d if d and d.year >= 2000 else None


class WorldAquatics(Fournisseur):
    nom = "worldaquatics"
    delai = 4.0

    def __init__(self, *args, fixtures: dict | None = None, precedent=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}
        self._precedent = Precedent(precedent)
        self._deja: dict[str, dict] | None = None
        self._liste: list[dict] | None = None
        self._lus = 0

    def _get(self, chemin: str, params: dict | None = None):
        if self.hors_ligne:
            cle = f"worldaquatics:{chemin}" + (f"?page={params['page']}" if params else "")
            if cle not in self.fixtures:
                raise SourceIndisponible(f"{self.nom} : pas de fausse donnée pour {cle}")
            return self.fixtures[cle]
        return self.get_json(BASE + chemin, params=params)

    def _competitions(self, jours_resultats: int) -> list[dict]:
        if self._liste is None:
            debut = self.maintenant - timedelta(days=jours_resultats + 30)  # un championnat commencé avant la fenêtre
            fin = self.maintenant + timedelta(days=365 * ANNEES_A_VENIR)
            liste, page, pages = [], 0, 1
            while page < min(pages, MAX_PAGES):
                data = self._get("competitions", {
                    "pageSize": TAILLE_PAGE, "page": page, "disciplines": "SW",
                    "venueDateFrom": debut.strftime("%Y-%m-%dT00:00:00+00:00"),
                    "venueDateTo": fin.strftime("%Y-%m-%dT00:00:00+00:00")})
                if not isinstance(data, dict) or not isinstance(data.get("content"), list):
                    raise SourceIndisponible(f"{self.nom} : réponse inattendue")
                liste += [c for c in data["content"] if isinstance(c, dict)]
                info = data.get("pageInfo")
                nombre = info.get("numPages") if isinstance(info, dict) else 1
                pages = nombre if isinstance(nombre, int) else 1
                page += 1
            self._liste = liste
        return self._liste

    def _publiees(self) -> dict[str, dict]:
        """Courses déjà sur notre site : elles ne sont pas relues."""
        if self._deja is None:
            self._deja = {e["id"]: e for e in self._precedent._charger("natation")
                          if str(e.get("id", "")).startswith("wa:") and isinstance(e.get("resultat"), dict)}
        return self._deja

    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        type_voulu = competition.get("world_aquatics")
        if not type_voulu:
            return []
        epreuves = []
        debut_fenetre = self.maintenant - timedelta(days=jours_resultats)
        for c in self._competitions(jours_resultats):
            type_ = c.get("competitionType")
            if not isinstance(type_, dict) or type_.get("name") != type_voulu or "cancelled" in str(c.get("name")).lower():
                continue
            debut, fin = _date_reelle(c.get("venueDateFrom")), _date_reelle(c.get("venueDateTo"))
            ident = c.get("id")
            if not isinstance(ident, int) or isinstance(ident, bool) or not debut or not fin:
                continue
            fin = fin.replace(hour=23, minute=59)
            if fin < debut_fenetre:
                continue
            epreuves += self._championnat(competition, c, ident, debut, fin)
        return epreuves

    def _championnat(self, competition: dict, c: dict, ident: int, debut, fin) -> list[dict]:
        lieu = c.get("location") if isinstance(c.get("location"), dict) else {}
        code = lieu.get("countryCode")
        commun = {"type": "epreuve", "sport": "natation", "niveau": "pro", "competition": competition["nom"],
                  "competition_id": competition["id"], "discipline": "bassin", "categorie": competition["categorie"],
                  "ville": VILLES.get(str(lieu.get("city")), lieu.get("city")), "pays": code if isinstance(code, str) and _NATION.fullmatch(code) else None,
                  "date_confirmee": c.get("dateTbc") is not True, "etapes": [], "tv": [], "source": self.nom}
        courses, dates_natation = [], False
        if debut - timedelta(days=60) <= self.maintenant:  # plus tôt, le programme n'est pas publié
            bassin = self._programme(ident)
            d, f = _date_reelle(bassin.get("SportStartDate")), _date_reelle(bassin.get("SportEndDate"))
            if d and f and d <= f:
                debut, fin, dates_natation = d.replace(hour=0, minute=0, second=0), f.replace(hour=23, minute=59), True
            if debut <= self.maintenant:
                courses = self._courses(commun, bassin)
        if courses and fin < self.maintenant:
            return courses
        # À venir, en cours, ou fini sans détail publié : le championnat lui-même
        autres = isinstance(c.get("disciplines"), list) and len(c["disciplines"]) > 1
        nom = competition["nom"]
        if autres and not dates_natation:  # les dates couvrent aussi le plongeon, le water-polo… : on le dit
            nom = f"{nom} (dates de tous les sports aquatiques)"
        return courses + [{**commun, "id": f"wa:c{ident}", "nom": nom, "genre": "mixte",
                           "debut": debut.strftime("%Y-%m-%dT%H:%M:%SZ"), "fin": fin.strftime("%Y-%m-%dT%H:%M:%SZ"),
                           "statut": statut_par_dates(debut, fin, self.maintenant), "resultat": None}]

    def _programme(self, ident: int) -> dict:
        data = self._get(f"competitions/{ident}/events")  # en panne : build.py reprend toute la compétition déjà publiée
        sports = data.get("Sports") if isinstance(data, dict) else None
        return next((s for s in sports or [] if isinstance(s, dict) and s.get("Code") == "SW"), {})

    def _courses(self, commun: dict, bassin: dict) -> list[dict]:
        sortie = []
        for x in bassin.get("DisciplineList") or []:
            if not isinstance(x, dict) or x.get("Gender") not in GENRES:
                continue
            genre = GENRES[x["Gender"]]
            nom, ident = nom_course(x.get("DisciplineName"), genre), str(x.get("Id") or "")
            manches = [h for h in x.get("HeatList") or [] if isinstance(h, dict) and h.get("Phase") == "Finals"]
            if not nom or not _UUID.fullmatch(ident) or not manches or any(h.get("ResultStatus") != "OFFICIAL" for h in manches):
                continue  # sans nom de course (Euros), World Aquatics ne publie pas le résultat ; ou finale pas encore nagée
            cle = f"wa:{ident}"
            if cle in self._publiees():
                sortie.append(dict(self._publiees()[cle]))
                continue
            if self._lus >= MAX_RESULTATS:
                continue
            self._lus += 1
            try:
                data = self._get(f"events/{ident}")
            except SourceIndisponible as exc:
                log.info("%s", exc)
                continue
            if not isinstance(data, dict):
                continue
            quand = _date_reelle(data.get("EventResultUtcDateTime"))
            resultat = podium_et_francais(lignes_course(data.get("Heats")))
            if not quand or not resultat:
                continue
            sortie.append({**commun, "id": cle, "nom": nom, "genre": genre, "debut": quand.strftime("%Y-%m-%dT%H:%M:%SZ"),
                           "fin": None, "date_confirmee": True, "statut": "termine", "resultat": resultat})
        return sortie
