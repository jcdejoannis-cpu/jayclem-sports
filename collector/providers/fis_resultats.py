"""Ski alpin et ski nordique : calendrier et résultats officiels de la FIS (www.fis-ski.com, pages « DB »).

Ce n'est pas une API : on lit trois sortes de pages publiques (robots.txt de la FIS : /DB autorisé).
    calendar-results.html?sectorcode=AL&seasoncode=2027&categorycode=WC   -> les étapes (eventid) de la saison
    event-details.html?sectorcode=AL&eventid=…                             -> les courses (raceid, date, discipline, genre)
    results.html?sectorcode=AL&raceid=…                                    -> le classement (tableau « events-info-results »)
    cup-standings.html?sectorcode=AL&seasoncode=2027&cupcode=WC&gendercode=W -> le classement général de la Coupe du monde

Bloc `fis:` d'une compétition dans config.yaml : {secteurs: [AL], categorie: WC}.
    AL ski alpin, CC ski de fond, JP saut à ski, NK combiné nordique ; WC Coupe du monde, WSC Mondiaux.
    Les étapes du Tour de Ski portent la catégorie SWC : elles comptent dans la Coupe du monde.
La FIS publie souvent le jour avant l'heure : la course est gardée sans heure (« T00:00:00Z »). Pour le saut et le combiné,
l'heure est alors cherchée dans le programme officiel de l'étape (`fis_programme.py`).

Seuls le rang, le nom, la nation et le temps (ou les points) sont gardés : ni code FIS, ni année de naissance, ni
dossard, ni marque de skis, ni les noms du jury (autre tableau de la page, jamais lu).
Les courses finies dont le résultat est déjà publié sur notre site sont reprises de la publication précédente
(dossier `precedent/`, revalidé) au lieu d'être relues à chaque collecte.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import fis_programme
from .athletes_uci import nom_uci
from .base import (Fournisseur, SourceIndisponible, ecart_court, podium_et_francais, resultats_precedents,
                   statut_par_dates, tableau_general)
from .pays import nom_equipe_nationale

log = logging.getLogger("collecteur")

SITE = "https://www.fis-ski.com/DB"
SECTEURS = {"AL": "alpine-skiing", "CC": "cross-country", "JP": "ski-jumping", "NK": "nordic-combined"}
TAILLE_MAX = 2_000_000
MAX_ETAPES = 60          # étapes lues par secteur et par saison
MAX_RESULTATS = 120      # pages de résultats lues par collecte (les autres attendront la suivante)
SECTEURS_PROGRAMME = {"JP", "NK"}  # sports dont le programme officiel a été comparé aux heures publiées
MAX_PROGRAMMES = 25      # programmes (PDF) lus par collecte
JOURS_PROGRAMME = 60     # pas plus loin : les programmes lointains sont vides
GENRES = {"W": "femmes", "M": "hommes", "A": "mixte"}

DISCIPLINES_ALPIN = [  # l'ordre compte : « Giant Slalom » avant « Slalom », « Parallel » avant tout
    ("parallel", "parallele", "Parallèle"), ("giant slalom", "geant", "Géant"), ("super g", "super_g", "Super-G"),
    ("super-g", "super_g", "Super-G"), ("downhill", "descente", "Descente"), ("combined", "combine", "Combiné"),
    ("slalom", "slalom", "Slalom"),
]
DISCIPLINE_SECTEUR = {"CC": "fond", "JP": "saut", "NK": "combine_nordique"}
MOTS = [  # traduction des formats du nordique (le reste du nom est gardé tel quel)
    ("Interval Start", "départ individuel"), ("Mass Start", "départ groupé"), ("Team Sprint", "sprint par équipes"),
    ("Sprint Final", "sprint"), ("Pursuit", "poursuite"), ("Relay", "relais"), ("Classic", "classique"),
    ("Free", "libre"), ("Individual Gundersen", "Gundersen"), ("Large Hill", "grand tremplin"),
    ("Normal Hill", "tremplin normal"), ("Flying Hill", "tremplin de vol"), ("Individual", "individuel"),
    ("Mixed Team", "par équipes mixte"), ("Team", "par équipes"),
]
GENRE_TEXTE = {"femmes": "femmes", "hommes": "hommes", "mixte": "mixte"}

_ETAPE = re.compile(r'<div class="table-row reset-padding"[^>]*\bid="(\d{1,9})"(.*?)(?=<div class="table-row reset-padding"|$)', re.S)
_LIEU = re.compile(r'class="clip bold font_md_large[^"]*">\s*([^<]{1,80}?)\s*</div>')
_NATION = re.compile(r'country__name-short">([A-Z]{3})<')
_COURSE_DEBUT = '<div class="table-row reset-padding '
_RACEID = re.compile(r'results\.html\?sectorcode=[A-Z]{2}&amp;raceid=(\d{1,9})')
_ISO = re.compile(r'data-iso-date="(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2})"')
_JOUR = re.compile(r'data-date="(\d{4}-\d{2}-\d{2})"')
# Une ligne par coureur ; dans une course par équipes, une ligne par nation (« table-row_theme_main ») puis une par équipier
# (« table-row_theme_additional »), sans place : seules les nations sont lues.
_LIGNE = re.compile(r'<a class="table-row( table-row_theme_main[^"]*)?"[^>]*>(.*?)</a>', re.S)
_DIV = re.compile(r'<div class="([^"]*)"[^>]*>\s*([^<]*?)\s*</div>')
_NOM = re.compile(r'athlete-name">\s*([^<]{1,100}?)\s*</div>')
_COUREUR = '<(?:a|div) class="table-row\\s+reset-padding"'  # le leader, avec son dossard, est un <div> ; les autres un <a>
_LIGNE_GENERAL = re.compile(rf'{_COUREUR}[^>]*>(.*?)(?={_COUREUR}|$)', re.S)
_NOM_GENERAL = re.compile(r'justify-left bold align-xs-top">(.*?)</div>', re.S)
_GENERAL = re.compile(r'>ALL</div>(.*?)(?:>[A-Z]{2,4}</div>|$)', re.S)  # la colonne « Overall », avant celles des disciplines
_VALEUR = re.compile(r'justify-right bold">([^<]*)</div>')
_TEMPS = re.compile(r"^[+-]?\d{1,3}(:\d{2}){0,2}(\.\d{1,3})?$")
_POINTS = re.compile(r"^\d{1,4}(\.\d)?$")  # saut : « 299.5 », et « 1012.4 » pour une équipe


def date_course(bloc: str) -> datetime | None:
    """Date et heure d'une course (UTC). Sans heure publiée, ou heure impossible (« 02:15 » à la place de 14:15) : le jour
    seul, à minuit pile, que l'appli affiche sans heure."""
    iso, jour = _ISO.search(bloc), _JOUR.search(bloc)
    try:
        if iso:
            locale = datetime.fromisoformat(iso.group(1))
            if locale.hour >= 6:
                return locale.astimezone(timezone.utc)
            return datetime(locale.year, locale.month, locale.day, tzinfo=timezone.utc)
        return datetime.strptime(jour.group(1), "%Y-%m-%d").replace(tzinfo=timezone.utc) if jour else None
    except ValueError:
        return None


def texte_cellules(bloc: str) -> list[str]:
    t = re.sub(r"<[^>]+>", "|", bloc)
    return [c for c in (html.unescape(x).strip() for x in re.sub(r"\s+", " ", t).split("|")) if c]


def discipline_et_nom(secteur: str, libelle: str) -> tuple[str, str] | None:
    """(discipline de l'appli, nom affiché) d'après le libellé FIS de la course."""
    bas = libelle.lower()
    if secteur == "AL":
        for anglais, code, francais in DISCIPLINES_ALPIN:
            if anglais in bas:
                return code, ("Combiné par équipes" if "team" in bas and code == "combine" else francais)
        return None
    if secteur not in DISCIPLINE_SECTEUR:
        return None
    nom = libelle
    for anglais, francais in MOTS:
        nom = nom.replace(anglais, francais)
    nom = re.sub(r"(\d)km\b", r"\1 km", nom).strip()
    prefixe = {"CC": "", "JP": "Saut, ", "NK": "Combiné nordique, "}[secteur]
    # après « Saut, » : les mots traduits sont déjà en minuscules ; un nom propre (« Gundersen ») garde sa majuscule
    return DISCIPLINE_SECTEUR[secteur], (prefixe + nom if prefixe else nom[:1].upper() + nom[1:])


def saisons(maintenant: datetime) -> list[int]:
    """Saison FIS en cours (« 2027 » = 2026-2027, à partir de juillet) et la précédente d'avril à octobre."""
    en_cours = maintenant.year + 1 if maintenant.month >= 7 else maintenant.year
    return [en_cours - 1, en_cours] if 4 <= maintenant.month <= 10 else [en_cours]


class FISResultats(Fournisseur):
    nom = "fis"
    delai = 1.0

    def __init__(self, *args, fixtures: dict | None = None, precedent: str | Path | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}
        self.precedent = Path(precedent) if precedent else None
        self._deja: dict[str, dict] | None = None   # id d'épreuve -> résultat publié la fois précédente
        self._lus = 0                                # pages de résultats lues pendant cette collecte
        self._programmes = 0                         # programmes (PDF) lus pendant cette collecte

    # --- Lecture ---------------------------------------------------------------
    def _page(self, chemin: str) -> str:
        if self.hors_ligne:
            page = self.fixtures.get(f"fis:{chemin}")
            if not isinstance(page, str):
                raise SourceIndisponible(f"{self.nom} : page absente des fausses données ({chemin})")
            return page
        return self.get_texte(f"{SITE}/{chemin}", TAILLE_MAX)[0]

    def _resultats_precedents(self) -> dict[str, dict]:
        if self._deja is None:  # « ski » : fichier d'avant la séparation des sports
            self._deja = resultats_precedents(self.precedent, ("ski_alpin", "ski_nordique", "ski"), "fis:")
        return self._deja

    # --- Classement général -------------------------------------------------------
    def classements(self, competition: dict) -> dict | None:
        """Coupe du monde : femmes et hommes, saison en cours (rien avant la première course)."""
        regle = competition.get("fis")
        if not isinstance(regle, dict) or regle.get("categorie") != "WC":
            return None
        saison, tableaux = saisons(self.maintenant)[-1], []
        for secteur in regle.get("secteurs") or []:
            if secteur not in SECTEURS:
                continue
            for titre, code in (("Femmes", "W"), ("Hommes", "M")):
                page = self._page(f"{SECTEURS[secteur]}/cup-standings.html?sectorcode={secteur}&seasoncode={saison}&cupcode=WC"
                                  f"&disciplinecode=ALL&gendercode={code}")
                tableaux.append(tableau_general(titre, lignes_general(page), self.nom))
        tableaux = [t for t in tableaux if t]
        return {"competition_id": competition["id"], "saison": f"{saison - 1}-{saison % 100:02d}", "tableaux": tableaux} if tableaux else None

    # --- Épreuves -----------------------------------------------------------------
    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        regle = competition.get("fis")
        if not isinstance(regle, dict):
            return []
        categorie = str(regle.get("categorie") or "")
        secteurs = [s for s in regle.get("secteurs") or [] if s in SECTEURS]
        if not re.fullmatch(r"[A-Z]{2,4}", categorie) or not secteurs:
            raise SourceIndisponible(f"{self.nom} : réglage fis invalide ({competition['id']})")
        debut_fenetre = self.maintenant - timedelta(days=jours_resultats)
        epreuves: list[dict] = []
        pages_ok = 0
        for secteur in secteurs:
            for saison in saisons(self.maintenant):
                chemin = (f"{SECTEURS[secteur]}/calendar-results.html?eventselection=&place=&sectorcode={secteur}"
                          f"&seasoncode={saison}&categorycode={categorie}&disciplinecode=&gendercode=&racedate="
                          f"&racecodex=&nationcode=&seasonmonth=X-{saison}&saveselection=-1&seasonselection=")
                try:
                    calendrier = self._page(chemin)
                except SourceIndisponible:
                    continue
                pages_ok += 1
                for ident, bloc in _ETAPE.findall(calendrier)[:MAX_ETAPES]:
                    lieu = _LIEU.search(bloc)
                    nation = _NATION.search(bloc)
                    if nation and nation.group(1) == "FIS":
                        continue  # « FIS Tour de Ski », « FIS Four Hills Tournament » : le total d'une tournée, pas une étape
                    epreuves += self._etape(competition, secteur, categorie, saison, ident,
                                            html.unescape(lieu.group(1)).strip() if lieu else None,
                                            nation.group(1) if nation else None, debut_fenetre)
        if not pages_ok:
            raise SourceIndisponible(f"{self.nom} : aucun calendrier lisible pour {competition['id']}")
        return epreuves

    def _etape(self, competition, secteur, categorie, saison, ident, lieu, nation, debut_fenetre) -> list[dict]:
        try:
            page = self._page(f"general/event-details.html?sectorcode={secteur}&eventid={ident}&seasoncode={saison}")
        except SourceIndisponible as exc:
            log.info("%s", exc)
            return []
        sortie, sans_heure = [], []
        categories = {categorie, "SWC"} if categorie == "WC" else {categorie}
        for bloc in page.split(_COURSE_DEBUT)[1:]:
            race = _RACEID.search(bloc)
            debut = date_course(bloc)
            if not race or debut is None:
                continue
            cellules = texte_cellules(bloc)
            # … libellé, libellé, catégorie (WC, QUA…), genre (W, M, A) …
            trouve = next((i for i in range(1, len(cellules) - 1)
                           if cellules[i] in categories and cellules[i + 1] in GENRES), None)
            if trouve is None:
                continue  # qualification, entraînement ou autre catégorie
            dn = discipline_et_nom(secteur, cellules[trouve - 1])
            if not dn or "overall" in cellules[trouve - 1].lower():
                continue
            if debut < debut_fenetre:
                continue
            genre = GENRES[cellules[trouve + 1]]
            annulee = re.search(  # « status__item_cancelled » sur les pages actuelles
                r'status__item_(?:selected|cancelled)"\s+title="Cancelled"', bloc) is not None
            donnees = re.search(r'status__item_selected"\s+title="Data available"', bloc) is not None
            ident_course = f"fis:{race.group(1)}"
            statut = "annule" if annulee else statut_par_dates(debut, None, self.maintenant)
            resultat = None
            if statut == "termine" and donnees:
                resultat = self._resultat(secteur, race.group(1), ident_course)
            sortie.append({
                "id": ident_course,
                "type": "epreuve",
                "sport": competition["sport"],
                "niveau": "pro",
                "genre": genre,
                "competition": competition["nom"],
                "competition_id": competition["id"],
                "nom": ("Tour de Ski, " if cellules[trouve] == "SWC" else "") + f"{dn[1]} {GENRE_TEXTE[genre]}",
                "discipline": dn[0],
                "categorie": competition.get("categorie", "coupe_du_monde"),
                "debut": debut.strftime("%Y-%m-%dT%H:%M:%SZ"),
                "fin": None,
                "date_confirmee": True,
                "ville": lieu,
                "pays": nation,
                "statut": statut,
                "etapes": [],
                "resultat": resultat,
                "tv": [],
                "source": self.nom,
            })
            if (secteur in SECTEURS_PROGRAMME and statut != "annule" and not resultat and (debut.hour, debut.minute) == (0, 0)
                    and timedelta(days=-1) <= debut - self.maintenant <= timedelta(days=JOURS_PROGRAMME)):
                sans_heure.append((sortie[-1], (debut.date(), cellules[trouve], genre, "team" in cellules[trouve - 1].lower())))
        if sans_heure:
            self._completer_heures(page, sans_heure, nation, lieu)
        return sortie

    def _completer_heures(self, page: str, courses: list[tuple[dict, tuple]], nation, lieu) -> None:
        """Heures lues dans le programme officiel de l'étape. Un doute (deux courses possibles, fuseau inconnu) : sans heure."""
        lien = fis_programme.lien_programme(page)
        if not lien or self._programmes >= MAX_PROGRAMMES:
            return
        self._programmes += 1
        try:
            horaires = fis_programme.horaires(self._texte_programme(lien))
        except SourceIndisponible as exc:
            log.info("%s", exc)
            return
        cles = [cle for _, cle in courses]
        trouvees = 0
        for epreuve, cle in courses:
            heure = horaires.get(cle) if cles.count(cle) == 1 else None
            debut = fis_programme.en_utc(cle[0], heure, nation, lieu) if heure else None
            if debut:
                epreuve["debut"] = debut.strftime("%Y-%m-%dT%H:%M:%SZ")
                epreuve["statut"] = statut_par_dates(debut, None, self.maintenant)
                trouvees += 1
        log.info("%s : programme de %s, %d heure(s) sur %d", self.nom, lieu, trouvees, len(courses))

    def _texte_programme(self, lien: str) -> str:
        if self.hors_ligne:
            texte = self.fixtures.get(f"fis:{lien}")
            if not isinstance(texte, str):
                raise SourceIndisponible(f"{self.nom} : programme absent des fausses données")
            return texte
        return fis_programme.texte_du_pdf(self.get_octets(lien, fis_programme.TAILLE_MAX_PDF))

    def _resultat(self, secteur: str, raceid: str, ident: str) -> dict | None:
        deja = self._resultats_precedents().get(ident)
        if deja:
            return deja
        if self._lus >= MAX_RESULTATS:
            return None  # lu à la prochaine collecte
        self._lus += 1
        try:
            page = self._page(f"general/results.html?sectorcode={secteur}&raceid={raceid}")
        except SourceIndisponible as exc:
            log.info("%s", exc)
            return None
        return podium_et_francais(lignes_resultats(page, points=secteur == "JP"))


def lignes_general(page: str) -> list[dict]:
    """Classement général : place, nom, nation et points de la colonne « Overall ». Les coureurs sans place ni point sont ignorés."""
    lignes = []
    for bloc in _LIGNE_GENERAL.findall(page):
        general = _GENERAL.search(bloc)
        valeurs = [re.sub(r"[\s'’]", "", html.unescape(v)) for v in _VALEUR.findall(general.group(1))] if general else []
        if len(valeurs) >= 2 and not valeurs[0] and not re.search(r"\d", valeurs[1]):
            continue  # classé dans une discipline (meilleur sauteur…), pas au général
        nom = _NOM_GENERAL.search(bloc)
        nation = _NATION.search(bloc)
        texte = " ".join(html.unescape(re.sub(r"<[^>]*>", " ", nom.group(1))).split()) if nom else ""
        chiffres = len(valeurs) >= 2 and valeurs[0].isdigit() and re.fullmatch(r"\d+(\.\d+)?", valeurs[1])
        lignes.append({"rang": int(valeurs[0]) if chiffres else None, "nom": nom_uci(texte), "nation": nation.group(1) if nation else None,
                       "points": float(valeurs[1]) if chiffres else None})
    return lignes


def lignes_resultats(page: str, points: bool = False) -> list[dict]:
    """Lignes du tableau de résultats d'une course (et seulement de celui-ci)."""
    debut = page.find('id="events-info-results"')
    if debut < 0:
        return []
    lignes = []
    for equipe, bloc in _LIGNE.findall(page[debut:]):
        divs = _DIV.findall(bloc)
        if not divs or not divs[0][1].isdigit():
            continue  # abandon, disqualification : pas de rang
        nom = _NOM.search(bloc)
        brut = nom.group(1) if nom else next((v for c, v in divs if "justify-left bold" in c and re.search(r"[A-Za-z]", v)), "")
        brut = html.unescape(brut)
        nation = _NATION.search(bloc)
        total = next((v for c, v in divs if "blue" in c and (_POINTS if points else _TEMPS).match(v)), None)
        if equipe and not total:  # combiné alpin par équipes : le temps du vainqueur n'est pas en bleu
            total = next((v for _, v in divs if ":" in v and _TEMPS.match(v)), None)
        ecart = next((v for c, v in divs if v.startswith("+") and _TEMPS.match(v)), None)
        valeur = ecart or total
        if valeur and points and not ecart:
            valeur = f"{valeur} pts"
        lignes.append({"rang": int(divs[0][1]), "nom": nom_equipe_nationale(brut) if equipe else nom_uci(brut),
                       "nation": nation.group(1) if nation else None, "ecart": ecart_court(valeur)})
    return lignes
