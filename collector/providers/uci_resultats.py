"""Courses UCI (cyclocross, route, VTT cross-country) : calendrier à venir et résultats, sources officielles de l'UCI.

Deux adresses publiques, gratuites et sans clé (robots.txt : tout autorisé) :
  - résultats (DataRide, dataride.uci.ch, le site de résultats de l'UCI) : seulement les courses déjà commencées
        GET  /iframe/GetDisciplineSeasons/?disciplineId=3     saisons (cyclocross = 3, VTT = 7, route = 10)
        POST /iframe/Competitions/                            compétitions d'une saison (filtre SeasonId)
        POST /iframe/Races/                                   courses d'une compétition (Élite hommes, Juniors femmes…)
        POST /iframe/Events/                                  classement(s) d'une course
        POST /iframe/Results/                                 lignes du classement
        POST /iframe/ObjectRankings/                          classement général d'une Coupe du monde (bloc `classements`)
  - calendrier (www.uci.org/api/calendar/upcoming?discipline=CRO ou MTB, le calendrier du site de l'UCI) : courses
    à venir. Pour la route, les courses à venir viennent du calendrier de référence (calendriers/cyclisme.yaml).

  - heures de départ (Coupe du monde de cyclocross) : page « competition hub » de la saison, sur www.uci.org, trouvée par le
    plan du site (sitemap.xml). Championnats de France et du monde : calendriers/cyclocross.yaml, à la main.

Une compétition de config.yaml dit quoi garder (bloc `uci:`) :
  - horaires : fin de l'adresse de la page des heures de départ (« uci-cyclo-cross-world-cup ») ;
  - classe : classe UCI ou liste de classes (CDM = Coupe du monde, CM = Mondiaux, CC = continentaux, CN = nationaux,
    1.UWT / 2.UWT = World Tour, 1.WWT / 2.WWT = Women's World Tour) ;
  - nom : morceau(x) du nom anglais, tous présents ; parmi : liste de noms, l'un d'eux présent ; pays éventuel ;
  - courses : morceaux du nom de la course à garder (« Final Classification » = classement général d'un Tour) ;
  - types : types de course gardés (XCO, XCC pour le VTT ; la descente DHI est ignorée) ;
  - categories : catégories gardées (par défaut élites, espoirs et juniors).
Chaque course terminée devient une épreuve (« Manche 3 – Glasgow · Élite hommes ») avec les 30 premiers et tous
les Français. Une course à venir est une seule épreuve par compétition, sans genre précis (« mixte »), jusqu'à ce
que ses résultats arrivent ; si les heures de départ sont connues, une épreuve pour les élites femmes et une pour les
élites hommes (sur route : une pour les hommes, une pour les femmes, d'après la classe de la page de détail). La date de naissance, l'âge, le dossard et l'équipe que donne la source ne sortent jamais d'ici.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

from .athletes_uci import date_net, nom_uci
from .base import Fournisseur, SourceIndisponible, ecart_court, podium_et_francais, resultats_precedents, tableau_general
from .precedent import Precedent

log = logging.getLogger("collecteur")

DATARIDE = "https://dataride.uci.ch/iframe/"
CALENDRIER = "https://www.uci.org/api/calendar/upcoming"
DISCIPLINES = {3, 7, 10}  # cyclocross, VTT, route
CODES_CALENDRIER = {3: ("CRO", "cyclo-cross"), 7: ("MTB", "mountain-bike"), 10: ("ROA", "road")}  # -> (code du calendrier, couleur des entrées)
PLAN_DU_SITE = "https://www.uci.org/sitemap.xml"
HORAIRES_LOCAUX = Path(__file__).resolve().parent.parent / "calendriers" / "cyclocross.yaml"
PARIS = ZoneInfo("Europe/Paris")
# Les heures publiées sont celles du lieu. Pays absent de cette table : heure ignorée plutôt que fausse.
FUSEAUX = {**dict.fromkeys(("AUT", "BEL", "CZE", "DEN", "ESP", "FRA", "GER", "ITA", "LUX", "NED", "POL", "SUI", "SVK"), PARIS),
           **dict.fromkeys(("GBR", "IRL"), ZoneInfo("Europe/London"))}
LIEUX = {"Wellington Racecourse": "Ostende"}  # nom de stade ou d'hippodrome donné par l'UCI -> ville
MAX_DETAILS = 40          # pages de détail lues par collecte (courses sur route à venir)
_MONDIAUX_ROUTE = re.compile(r"^\d{4} UCI (?:Cycling World Championships - Road|Road World Championships)$")
MAX_COMPETITIONS = 2000   # par saison (4 pages de 500)
MAX_COURSES = 120         # courses dont on lit les résultats, par collecte (les autres attendent la suivante)
TYPES = {  # type de course UCI -> (discipline de sports.yaml ou None = celle de la compétition, libellé)
    "XCO": ("xco", "XCO"), "XCC": ("xcc", "XCC"), "ITT": (None, "contre-la-montre"), "IRR": (None, "course en ligne"),
}
NOMS_ROUTE = [  # début du nom anglais ou local -> nom français (l'ordre compte)
    ("Milano-Sanremo Donne", "Milan-San Remo"), ("Milano-Sanremo", "Milan-San Remo"),
    ("Ronde van Vlaanderen", "Tour des Flandres"), ("Paris-Roubaix", "Paris-Roubaix"),
    ("Liège-Bastogne-Liège", "Liège-Bastogne-Liège"), ("Il Lombardia", "Tour de Lombardie"),
    ("Giro d'Italia", "Tour d'Italie"), ("Tour de France Femmes", "Tour de France Femmes"),
    ("Tour de France", "Tour de France"), ("La Vuelta", "Tour d'Espagne"), ("Vuelta España Femenina", "Tour d'Espagne"),
]
# Arrivées connues : le calendrier donne parfois une place (« Markt ») ou rien de sûr (« A DEFINIR »)
ARRIVEES_ROUTE = {"Milan-San Remo": "Sanremo", "Tour des Flandres": "Audenarde", "Paris-Roubaix": "Roubaix", "Liège-Bastogne-Liège": "Liège"}
MAX_LIGNES = 300          # lignes lues par classement
CATEGORIES = {  # catégorie UCI -> (genre, libellé)
    "Men Elite": ("hommes", "Élite hommes"),
    "Women Elite": ("femmes", "Élite femmes"),
    "Men Under 23": ("hommes", "Espoirs hommes"),
    "Women Under 23": ("femmes", "Espoirs femmes"),
    "Men Junior": ("hommes", "Juniors hommes"),
    "Women Junior": ("femmes", "Juniors femmes"),
}
MOIS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
_DATES = re.compile(r"^(\d{1,2}) ([A-Za-z]{3})(?: (\d{4}))?(?: - (\d{1,2}) ([A-Za-z]{3}) (\d{4}))?$")
_MANCHE = re.compile(r"World Cup #(\d{1,2}),\s*(.+)$", re.IGNORECASE)
_CLASSE = re.compile(r'"competitionClass":"([A-Z0-9.]{2,8})(?: - |")')  # page de détail : « 1.UWT - 1 day - UCI WorldTour »
_DETAIL = re.compile(r"/competition-details/\d{4}/ROA/\d{1,9}")
_MANCHE_HORAIRE = re.compile(r"\(([A-Z]{3})\)[| ]+[A-Z][a-z]{2} (\d{1,2} [A-Z][a-z]{2} \d{4})")       # « (BEL) | Sat 26 Dec 2026 »
_DEPART = re.compile(r"[A-Z][a-z]{2} (\d{1,2}) ([A-Z][a-z]{2})[| ]+(\d{1,2}):(\d{2})[| ]+((?:Wom|M)en (?:Elite|Under 23|Junior))")
_ID_CALENDRIER = re.compile(r"/competition-details/\d{4}/[A-Z]{2,4}/(\d{1,9})$")


def jour_local(d: datetime | None) -> str | None:
    """DataRide date les courses à minuit, heure d'Europe (« 22:00 UTC la veille ») : on garde le jour seul."""
    if d is None:
        return None
    return (d + timedelta(hours=12)).strftime("%Y-%m-%dT00:00:00Z")


def dates_calendrier(texte) -> tuple[str, str | None] | None:
    """« 29 Jan - 31 Jan 2027 » -> ("2027-01-29T00:00:00Z", "2027-01-31T00:00:00Z") ; « 19 Dec 2026 » -> (…, None)."""
    m = _DATES.match(" ".join(str(texte or "").split()))
    if not m:
        return None
    j1, m1, a1, j2, m2, a2 = m.groups()
    if not (a1 or a2):
        return None
    annee_fin = int(a2 or a1)
    try:
        if j2:
            fin = datetime(annee_fin, MOIS[m2.lower()], int(j2))
            debut = datetime(int(a1) if a1 else annee_fin, MOIS[m1.lower()], int(j1))
            if debut > fin:  # « 30 Dec - 02 Jan 2027 »
                debut = debut.replace(year=debut.year - 1)
            return debut.strftime("%Y-%m-%dT00:00:00Z"), fin.strftime("%Y-%m-%dT00:00:00Z")
        return datetime(int(a1), MOIS[m1.lower()], int(j1)).strftime("%Y-%m-%dT00:00:00Z"), None
    except (KeyError, ValueError, TypeError):
        return None


def heure_utc(jour: str, heures: int, minutes: int, fuseau: ZoneInfo) -> str:
    """("2026-12-26", 13, 40, Paris) -> "2026-12-26T12:40:00Z"."""
    local = datetime.strptime(jour, "%Y-%m-%d").replace(hour=heures, minute=minutes, tzinfo=fuseau)
    return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def lire_horaires(page: str) -> dict[tuple[str, str], str]:
    """Page « competition hub » de l'UCI -> {("2026-12-26", "Men Elite"): "2026-12-26T14:10:00Z"}. Le tableau est du HTML rangé
    dans du JSON (plusieurs fois échappé) : on enlève les balises et on ne garde que des dates, des heures et des catégories."""
    for _ in range(5):
        page = re.sub(r"\\+u([0-9a-fA-F]{4})", lambda m: chr(int(m.group(1), 16)), html.unescape(page))
    texte = re.sub(r"(?:\\+n|\s)+", " ", re.sub(r"<[^<>]*>", "|", re.sub(r"<!--.*?-->", "", page, flags=re.DOTALL)))
    texte = re.sub(r"[| ]*\|[| ]*", " | ", texte)
    manches, horaires = list(_MANCHE_HORAIRE.finditer(texte)), {}
    for i, m in enumerate(manches):
        fuseau, dates = FUSEAUX.get(m.group(1)), dates_calendrier(m.group(2))
        if not fuseau or not dates:
            continue
        reference = datetime.strptime(dates[0][:10], "%Y-%m-%d")
        for d in _DEPART.finditer(texte, m.end(), manches[i + 1].start() if i + 1 < len(manches) else len(texte)):
            try:
                jour = datetime(reference.year, MOIS[d.group(2).lower()], int(d.group(1)))
                if abs((jour - reference).days) <= 3:  # les juniors courent parfois la veille ; sinon ligne incohérente
                    cle = jour.strftime("%Y-%m-%d")
                    horaires[(cle, d.group(5))] = heure_utc(cle, int(d.group(3)), int(d.group(4)), fuseau)
            except (KeyError, ValueError):
                continue
    return horaires


def nom_route(nom_uci_competition: str) -> str | None:
    """« Giro d'Italia Women » -> « Tour d'Italie » ; course inconnue -> None."""
    nom = (nom_uci_competition or "").replace("Milano Sanremo", "Milano-Sanremo")
    for debut, francais in NOMS_ROUTE:
        if nom.startswith(debut):
            return francais
    return None


def nom_et_ville(nom_uci_competition: str, nom_competition: str, lieu: str | None) -> tuple[str, str | None]:
    """« 2026-2027 UCI Cyclo-cross World Cup #4, Antwerpen » -> ("Manche 4 – Antwerpen", "Antwerpen")."""
    m = _MANCHE.search(nom_uci_competition or "")
    if m:
        ville = m.group(2).strip()
        return f"Manche {int(m.group(1))} – {ville}", ville
    ville = (lieu or "").split(",")[0].strip() or None
    ville = LIEUX.get(ville, ville)
    route = nom_route(nom_uci_competition)
    return route or nom_competition, ville


class UCIResultats(Fournisseur):
    nom = "uci"
    delai = 1.0

    def __init__(self, *args, fixtures: dict | None = None, precedent=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}
        self.precedent = precedent
        self._deja: dict[str, dict] | None = None   # id d'épreuve -> résultat publié la fois précédente
        self._saisons: dict[int, list[int]] = {}
        self._noms_saisons: dict[int, str] = {}      # 472 -> « 2027 »
        self._competitions: dict[tuple[int, int], list[dict]] = {}
        self._calendriers: dict[int, list[dict]] = {}
        self._courses_lues = 0
        self._horaires: dict[str, dict[tuple[str, str], str]] = {}  # compétition -> heures de départ
        self._classes: dict[str, str] = {}           # page de détail d'une course sur route -> sa classe (« 1.UWT »)

    # ------------------------------------------------------------------ accès aux sources
    def _fixture(self, cle: str):
        cle = "uci:" + cle
        if cle not in self.fixtures:
            raise SourceIndisponible(f"{self.nom} : pas de fixture pour {cle}")
        return self.fixtures[cle]

    def _post(self, endpoint: str, donnees: dict, cle: str):
        if self.hors_ligne:
            return self._fixture(cle)
        return self.post_json(DATARIDE + endpoint, donnees)

    def _saisons_utiles(self, discipline: int, jours_resultats: int) -> list[int]:
        """Les saisons qui touchent la fenêtre [maintenant - jours_resultats, maintenant]."""
        if discipline in self._saisons:
            return self._saisons[discipline]
        if self.hors_ligne:
            saisons = self._fixture(f"saisons-{discipline}")
        else:
            saisons = self.get_json(DATARIDE + "GetDisciplineSeasons/", params={"disciplineId": discipline})
        if not isinstance(saisons, list):
            raise SourceIndisponible("uci : liste des saisons inattendue")
        debut_fenetre = self.maintenant - timedelta(days=jours_resultats)
        utiles = []
        for s in saisons:
            if not isinstance(s, dict) or not str(s.get("Id", "")).isdigit():
                continue
            debut, fin = date_net(s.get("StartDate")), date_net(s.get("EndDate"))
            if debut and fin and debut <= self.maintenant and fin >= debut_fenetre:
                utiles.append(int(s["Id"]))
                self._noms_saisons[int(s["Id"])] = str(s.get("Name") or s.get("Year") or "en cours")[:12]
        self._saisons[discipline] = utiles[:2]
        return self._saisons[discipline]

    def classements(self, competition: dict) -> dict | None:
        """Classement général d'une Coupe du monde (`uci: {classements: {femmes: 415, hommes: 414}}`) : la saison en cours, ou celle qui vient de finir."""
        reglage = competition.get("uci") or {}
        numeros = reglage.get("classements") or {}
        if not numeros:
            return None
        discipline = int(reglage["discipline"])
        for saison in self._saisons_utiles(discipline, 180):
            tableaux = [tableau_general(titre, self._general(discipline, saison, int(numeros[genre]), categorie), self.nom)
                        for titre, genre, categorie in (("Femmes", "femmes", 23), ("Hommes", "hommes", 22)) if genre in numeros]
            tableaux = [t for t in tableaux if t]
            if tableaux:
                return {"competition_id": competition["id"], "saison": self._noms_saisons.get(saison, "en cours"), "tableaux": tableaux}
        return None

    def _general(self, discipline: int, saison: int, numero: int, categorie: int) -> list[dict]:
        donnees = {"rankingId": numero, "disciplineId": discipline, "rankingTypeId": 1, "take": 300, "skip": 0, "page": 1, "pageSize": 300}
        for i, (champ, valeur) in enumerate({"RaceTypeId": 0, "CategoryId": categorie, "SeasonId": saison, "MomentId": 0}.items()):
            donnees[f"filter[filters][{i}][field]"] = champ
            donnees[f"filter[filters][{i}][value]"] = valeur
        page = self._post("ObjectRankings/", donnees, f"general-{numero}-{saison}")
        data = page.get("data") if isinstance(page, dict) else None
        if not isinstance(data, list):
            raise SourceIndisponible("uci : classement général inattendu")
        lignes = []
        for x in data:
            x = x if isinstance(x, dict) else {}
            rang, points = x.get("Rank"), x.get("Points")
            lignes.append({"rang": rang if isinstance(rang, int) and rang > 0 else None, "nom": nom_uci(x.get("IndividualFullName") or x.get("DisplayName")),
                           "nation": str(x.get("NationName") or "").strip() or None, "points": points if isinstance(points, (int, float)) else None})
        return lignes

    def _competitions_saison(self, discipline: int, saison: int) -> list[dict]:
        cle = (discipline, saison)
        if cle in self._competitions:
            return self._competitions[cle]
        sortie, skip, taille = [], 0, 500
        while skip < MAX_COMPETITIONS:
            donnees = {"disciplineId": discipline, "take": taille, "skip": skip, "page": skip // taille + 1,
                       "pageSize": taille, "sort[0][field]": "StartDate", "sort[0][dir]": "desc"}
            for i, (champ, valeur) in enumerate({"RaceTypeId": 0, "CategoryId": 0, "SeasonId": saison}.items()):
                donnees[f"filter[filters][{i}][field]"] = champ
                donnees[f"filter[filters][{i}][value]"] = valeur
            page = self._post("Competitions/", donnees, f"competitions-{discipline}-{saison}-{skip}")
            data = page.get("data") if isinstance(page, dict) else None
            if not isinstance(data, list):
                raise SourceIndisponible("uci : liste des compétitions inattendue")
            sortie += [c for c in data if isinstance(c, dict)]
            skip += taille
            try:
                total = int(page.get("total") or 0)
            except (TypeError, ValueError):
                total = 0
            if not data or skip >= total:
                break
        self._competitions[cle] = sortie
        return sortie

    def _calendrier(self, discipline: int) -> list[dict]:
        """Entrées du calendrier à venir (une par compétition, les jours multiples regroupés)."""
        if discipline in self._calendriers:
            return self._calendriers[discipline]
        code, couleur = CODES_CALENDRIER[discipline]
        if self.hors_ligne:
            brut = self._fixture(f"calendrier-{code}")
        else:
            brut = self.get_json(CALENDRIER, params={"discipline": code})
        entrees, vues = [], set()
        mois = brut.get("items") if isinstance(brut, dict) else None
        if not isinstance(mois, list):
            raise SourceIndisponible("uci : calendrier inattendu")
        for m in mois:
            for jour in (m.get("items") if isinstance(m, dict) else None) or []:
                for c in (jour.get("items") if isinstance(jour, dict) else None) or []:
                    if not isinstance(c, dict) or c.get("colourCode") != couleur:
                        continue
                    lien = (c.get("detailsLink") or {}).get("url") if isinstance(c.get("detailsLink"), dict) else None
                    ident = _ID_CALENDRIER.search(str(lien or ""))
                    if not ident or ident.group(1) in vues:
                        continue
                    vues.add(ident.group(1))
                    entrees.append({**c, "_id": ident.group(1), "_lien": str(lien)})
        self._calendriers[discipline] = entrees
        return entrees

    def _horaires_de(self, competition: dict) -> dict[tuple[str, str], str]:
        """Heures de départ d'une compétition : {(jour, catégorie UCI): début en UTC}. Vide si personne ne les publie."""
        if competition["id"] not in self._horaires:
            horaires = {}
            for h in (yaml.safe_load(HORAIRES_LOCAUX.read_text(encoding="utf-8")) or {}).get("horaires") or []:
                if h["competition_id"] == competition["id"]:
                    heures, minutes = str(h["heure"]).split(":")
                    horaires[(h["jour"], h["categorie"])] = heure_utc(h["jour"], int(heures), int(minutes), PARIS)
            fin_adresse = (competition.get("uci") or {}).get("horaires")
            if fin_adresse:
                try:
                    horaires.update(self._horaires_uci(str(fin_adresse)))
                except SourceIndisponible as exc:  # jamais bloquant : les courses restent, avec les heures déjà publiées
                    log.warning("%s : heures de départ non lues (%s)", competition["id"], exc)
                    horaires.update(self._horaires_deja_publies(competition["id"]))
            self._horaires[competition["id"]] = horaires
        return self._horaires[competition["id"]]

    def _horaires_uci(self, fin_adresse: str) -> dict[tuple[str, str], str]:
        annee = self.maintenant.year - (self.maintenant.month < 7)  # saison de juillet à juin
        motif = re.compile(rf"/competition-hub/{annee}-{annee + 1}-{re.escape(fin_adresse)}/[A-Za-z0-9]{{8,40}}(?=</loc>)")
        trouve = motif.search(self._fixture("plan-du-site") if self.hors_ligne else self.get_texte(PLAN_DU_SITE)[0])
        if not trouve:
            raise SourceIndisponible(f"uci : pas de page {annee}-{annee + 1}")
        lien = trouve.group(0)
        horaires = lire_horaires(self._fixture(lien) if self.hors_ligne else self.get_texte("https://www.uci.org" + lien)[0])
        if not horaires:
            raise SourceIndisponible("uci : tableau des heures introuvable")
        return horaires

    def _horaires_deja_publies(self, competition_id: str) -> dict[tuple[str, str], str]:
        noms = {libelle: code for code, (_, libelle) in CATEGORIES.items()}
        return {(e["debut"][:10], noms[e["nom"].split(" · ")[-1]]): e["debut"]
                for e in Precedent(self.precedent)._charger("cyclocross")
                if e.get("competition_id") == competition_id and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:00Z", str(e.get("debut")))
                and not e["debut"].endswith("T00:00:00Z") and str(e.get("nom")).split(" · ")[-1] in noms}

    def _elites_a_venir(self, competition: dict, commun: dict, premier: str, dernier: str, deja: set) -> list[dict]:
        """Une compétition à venir dont on connaît les heures : les élites femmes et les élites hommes, chacune à son heure.
        L'identifiant de la compétition reste celui de la course hommes (« Mon programme » la retrouve)."""
        aujourdhui, sortie = self.maintenant.strftime("%Y-%m-%d"), []
        for (jour, categorie), debut in self._horaires_de(competition).items():
            if categorie.endswith("Elite") and premier <= jour <= dernier and jour >= aujourdhui:
                genre, libelle = CATEGORIES[categorie]
                sortie.append({**commun, "id": commun["id"] + ("-f" if genre == "femmes" else ""), "genre": genre, "debut": debut, "fin": None,
                               "nom": f"{commun['nom']} · {libelle}", "statut": self._statut(debut)})
        return [e for e in sortie if (e["debut"][:10], e["nom"].split(" · ")[-1]) not in deja]

    def _statut(self, debut: str) -> str:
        """Course sans résultat : à venir jusqu'à son heure de départ (ou jusqu'à son jour, si l'heure n'est pas connue)."""
        return "a_venir" if debut > self.maintenant.strftime("%Y-%m-%dT%H:%M:%SZ") else "en_cours"

    def _classe_route(self, entree: dict) -> str:
        """Classe officielle d'une course sur route à venir : le calendrier donne le même nom à Liège-Bastogne-Liège élites, espoirs
        et juniors ; seule la page de détail les distingue."""
        lien = entree["_lien"]
        if lien not in self._classes:
            if not _DETAIL.fullmatch(lien) or len(self._classes) >= MAX_DETAILS:
                raise SourceIndisponible("uci : page de détail refusée")
            page = self._fixture(lien) if self.hors_ligne else self.get_texte("https://www.uci.org" + lien, 1_000_000)[0]
            trouve = _CLASSE.search(html.unescape(page))
            if not trouve:
                raise SourceIndisponible("uci : classe d'une course introuvable")
            self._classes[lien] = trouve.group(1)
        return self._classes[lien]

    def _route_a_venir(self, competition: dict, reglage: dict) -> list[dict]:
        """Grands Tours, Monuments et Mondiaux à venir, hommes et femmes, avec les dates officielles de l'UCI."""
        epreuves, aujourdhui = [], self.maintenant.strftime("%Y-%m-%d")
        for c in self._calendrier(10):
            francais = nom_route(c.get("name"))
            if reglage.get("nom"):   # Mondiaux : « 2027 UCI Cycling World Championships - Road », « 2026 UCI Road World Championships »
                if not _MONDIAUX_ROUTE.search(str(c.get("name") or "")):
                    continue
            elif not francais or not self._retenue({"parmi": reglage.get("parmi")}, str(c.get("name")).replace("Milano Sanremo", "Milano-Sanremo"), None):
                continue
            dates = dates_calendrier(c.get("dates"))
            if not dates or (dates[1] or dates[0])[:10] < aujourdhui:
                continue
            classe = self._classe_route(c)
            if classe not in self._liste(reglage.get("classe")):
                continue  # espoirs, juniors, autre course au nom proche
            femmes = classe.endswith("WWT")
            epreuves.append({
                "id": f"uci:c{c['_id']}", "type": "epreuve", "sport": competition["sport"],
                "genre": "mixte" if classe == "CM" else "femmes" if femmes else "hommes",
                "competition": competition["nom"], "competition_id": competition["id"],
                "nom": (francais or competition["nom"]) + (" · Élite femmes" if femmes else ""),
                "discipline": competition["discipline"], "categorie": competition["categorie"], "debut": dates[0], "fin": dates[1],
                "ville": ARRIVEES_ROUTE.get(francais) or (re.split(r" - | / |,", str(c.get("venue") or ""))[0].strip() or None if classe == "CM" else None),
                "pays": c.get("country"), "statut": "a_venir" if dates[0][:10] > aujourdhui else "en_cours",
                "etapes": [], "resultat": None, "tv": [], "source": self.nom,
            })
        return epreuves

    # ------------------------------------------------------------------ choix et lecture
    @staticmethod
    def _liste(valeur) -> list[str]:
        if valeur in (None, ""):
            return []
        return [str(v) for v in valeur] if isinstance(valeur, list) else [str(valeur)]

    @classmethod
    def _retenue(cls, reglage: dict, nom: str, pays: str | None, classe: str | None = None) -> bool:
        if classe is not None and classe not in cls._liste(reglage.get("classe")):
            return False
        nom = (nom or "").lower()
        if not all(m.lower() in nom for m in cls._liste(reglage.get("nom"))):
            return False
        parmi = cls._liste(reglage.get("parmi"))
        if parmi and not any(m.lower() in nom for m in parmi):
            return False
        return not reglage.get("pays") or reglage["pays"] == pays

    def _resultat_deja_publie(self, ident: str) -> dict | None:
        if self._deja is None:  # « cyclisme » : fichier d'avant la séparation des sports
            self._deja = resultats_precedents(self.precedent, ("cyclisme_route", "cyclocross", "vtt", "cyclisme"), "uci:")
        return self._deja.get(ident)

    def _classement(self, discipline: int, race_id: int) -> dict | None:
        if self._courses_lues >= MAX_COURSES:
            return None
        self._courses_lues += 1
        evenements = self._post("Events/", {"disciplineId": discipline, "raceId": race_id}, f"events-{race_id}")
        if not isinstance(evenements, list) or not evenements:
            return None
        individuels = [e for e in evenements if isinstance(e, dict) and not e.get("IsTeamEvent")]
        if not individuels or not str(individuels[0].get("EventId", "")).isdigit():
            return None
        event_id = int(individuels[0]["EventId"])
        page = self._post("Results/", {"disciplineId": discipline, "eventId": event_id, "take": MAX_LIGNES, "skip": 0,
                                       "page": 1, "pageSize": MAX_LIGNES}, f"results-{event_id}")
        data = page.get("data") if isinstance(page, dict) else None
        lignes = []
        for r in (data if isinstance(data, list) else [])[:MAX_LIGNES]:
            if not isinstance(r, dict):
                continue
            try:
                rang = int(str(r.get("Rank")).strip())
            except ValueError:
                continue  # abandon, non-partant…
            nation = str(r.get("NationName") or "").strip()
            lignes.append({"rang": rang, "nom": nom_uci(r.get("DisplayName")),
                           "nation": nation if re.fullmatch(r"[A-Z]{3}", nation) else None,
                           "ecart": ecart_court(r.get("ResultValue"))})
        return podium_et_francais(lignes)

    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        if competition.get("source") != "uci":
            return []
        reglage = competition.get("uci") or {}
        try:
            discipline = int(reglage.get("discipline", 0))
        except (TypeError, ValueError):
            return []
        if discipline not in DISCIPLINES:
            return []
        epreuves, jours_vus, panne = [], set(), []
        debut_fenetre = self.maintenant - timedelta(days=jours_resultats)

        # 1. Courses commencées (DataRide) : une épreuve par course, avec résultats.
        try:
            for saison in self._saisons_utiles(discipline, jours_resultats):
                for c in self._competitions_saison(discipline, saison):
                    if not self._retenue(reglage, c.get("CompetitionName"), c.get("CountryIsoCode3"), c.get("ClassCode")):
                        continue
                    debut_comp = date_net(c.get("StartDate"))
                    if debut_comp is None or debut_comp > self.maintenant or debut_comp < debut_fenetre - timedelta(days=3):
                        continue
                    jours_vus.add(jour_local(debut_comp)[:10])
                    epreuves += self._courses(competition, reglage, discipline, c, debut_fenetre)
        except SourceIndisponible as exc:
            panne.append(str(exc))

        # 2. Courses à venir (calendrier de l'UCI) : une épreuve par compétition, sans résultat.
        if discipline == 10:  # route : une panne d'un côté ou de l'autre, et la publication précédente est reprise en entier
            if panne:
                raise SourceIndisponible(panne[0])
            def cle(e):
                return e["genre"], e["nom"], e["debut"][:4]
            deja = {cle(e) for e in epreuves}  # Tour en cours : DataRide le donne déjà
            return epreuves + [e for e in self._route_a_venir(competition, reglage) if cle(e) not in deja]
        try:
            deja = {(e["debut"][:10], e["nom"].split(" · ")[-1]) for e in epreuves}
            for c in self._calendrier(discipline):
                if not self._retenue(reglage, c.get("name"), c.get("country")):
                    continue
                dates = dates_calendrier(c.get("dates"))
                if not dates:
                    continue
                fin = dates[1] or dates[0]
                if fin[:10] < self.maintenant.strftime("%Y-%m-%d"):
                    continue
                nom, ville = nom_et_ville(c.get("name"), competition["nom"], c.get("venue"))
                commun = {
                    "id": f"uci:c{c['_id']}", "type": "epreuve", "sport": competition["sport"], "genre": "mixte",
                    "competition": competition["nom"], "competition_id": competition["id"], "nom": nom,
                    "discipline": competition["discipline"], "categorie": competition["categorie"],
                    "debut": dates[0], "fin": dates[1], "ville": ville, "pays": c.get("country"),
                    "statut": self._statut(dates[0]), "etapes": [], "resultat": None, "tv": [], "source": self.nom,
                }
                if any(k.endswith("Elite") and dates[0][:10] <= j <= fin[:10] for j, k in self._horaires_de(competition)):
                    epreuves += self._elites_a_venir(competition, commun, dates[0][:10], fin[:10], deja)
                elif dates[0][:10] not in jours_vus:
                    epreuves.append(commun)
        except SourceIndisponible as exc:
            panne.append(str(exc))

        if len(panne) == 2:
            raise SourceIndisponible(" ; ".join(panne))
        return epreuves

    def _courses(self, competition: dict, reglage: dict, discipline: int, c: dict, debut_fenetre: datetime) -> list[dict]:
        if not str(c.get("CompetitionId", "")).isdigit():
            return []
        courses = self._post("Races/", {"disciplineId": discipline, "competitionId": int(c["CompetitionId"]), "take": 40,
                                        "skip": 0, "page": 1, "pageSize": 40, "sort[0][field]": "Index",
                                        "sort[0][dir]": "asc"}, f"races-{c['CompetitionId']}")
        data = courses.get("data") if isinstance(courses, dict) else None
        categories = self._liste(reglage.get("categories")) or list(CATEGORIES)
        types = self._liste(reglage.get("types"))
        courses_gardees = [m.lower() for m in self._liste(reglage.get("courses"))]
        sortie = []
        for r in data if isinstance(data, list) else []:
            if not isinstance(r, dict) or r.get("CategoryCode") not in CATEGORIES or not str(r.get("Id", "")).isdigit():
                continue
            if r["CategoryCode"] not in categories:
                continue
            type_course = r.get("RaceTypeCode")
            if types and type_course not in types:
                continue  # ex. descente (DHI) dans une manche de VTT
            nom_course = str(r.get("RaceName") or "").lower()
            if courses_gardees and not any(m in nom_course for m in courses_gardees):
                continue  # ex. étapes d'un Tour : seul le classement final est gardé
            genre, libelle = CATEGORIES[r["CategoryCode"]]
            discipline_course, libelle_type = TYPES.get(type_course, (None, None))
            jour = date_net(r.get("StartDate"))
            if jour is None or jour < debut_fenetre:
                continue
            debut, fin = jour_local(jour), None
            termine = debut[:10] < self.maintenant.strftime("%Y-%m-%d")
            if "final classification" in nom_course:  # classement final d'un Tour : du premier au dernier jour
                debut_tour = date_net(c.get("StartDate"))
                if debut_tour and debut_tour < jour:
                    debut, fin = jour_local(debut_tour), jour_local(jour)
            debut = self._horaires_de(competition).get((debut[:10], r["CategoryCode"]), debut) if fin is None else debut
            ident = f"uci:r{r['Id']}"
            resultat = (self._resultat_deja_publie(ident) if termine else None) or self._classement(discipline, int(r["Id"]))
            nom, ville = nom_et_ville(c.get("CompetitionName"), competition["nom"], r.get("Venue"))
            if nom_route(c.get("CompetitionName")):
                libelle_type = None  # une classique ou un Tour : le nom suffit
            morceaux = [nom] + ([libelle_type] if libelle_type else []) + [libelle]
            if nom_route(c.get("CompetitionName")) and r["CategoryCode"] == "Men Elite":
                morceaux = [nom]  # « Tour de France », comme dans le calendrier de référence (pas de doublon)
            sortie.append({
                "id": ident, "type": "epreuve", "sport": competition["sport"], "genre": genre,
                "competition": competition["nom"], "competition_id": competition["id"], "nom": " · ".join(morceaux),
                "discipline": discipline_course or competition["discipline"], "categorie": competition["categorie"],
                "debut": debut, "fin": fin, "ville": ville, "pays": c.get("CountryIsoCode3"),
                "statut": "termine" if (termine or resultat) else self._statut(debut),
                "etapes": [], "resultat": resultat, "tv": [], "source": self.nom,
            })
        return sortie
