"""Fédération française de handball (www.ffhandball.fr) : source officielle du hand, pro et amateur.

Gratuit, sans clé ; robots.txt autorise tout (vérifié le 17/12/2026). Ce n'est pas une API : chaque page du site
contient ses données en JSON dans des balises <smartfire-component name="…" attributes="{…}">. On ne lit QUE ces
blocs JSON (jamais le HTML pour l'afficher, jamais de code exécuté) et tout passe ensuite par validate.py.
Si le site change de format, la compétition est déclarée en panne et le filet « collecte précédente » prend le relais.

Chemin suivi (relevé sur le site le 17/12/2026) :
  /competitions/                      -> redirige vers la saison en cours (/competitions/saison-2026-2027-22/)
  …/national/  ou  …/regional/?url_structure=<ligue>   -> liste des compétitions (nom, identifiant)
  …/<type>/<slug du nom>-<id>/        -> poules de la compétition, toutes ses équipes, dates des journées
  …/<type>/<slug>-<id>/poule-<p>/journee-<n>/  -> matchs de la journée : date (heure de Paris), équipes, scores

Champ `ffhb` d'une compétition dans config.yaml : {type: national | regional, nom: <début du nom FFHB>,
ligue: <ligue-region-sud-10> (régional seulement)}. Le nom est cherché dans la liste de la saison en cours, ce qui
évite de changer les identifiants chaque année. `ffhb_local: true` = ne lire que les poules où joue un club de la
zone locale (`ffhb_zone` de config.yaml : ville centre et rayon) ; sans cela, toutes les poules sont lues.
"""
from __future__ import annotations

import ast
import html
import json
import logging
import math
import re
import unicodedata

from .base import Fournisseur, SourceIndisponible, lire_date

log = logging.getLogger("collecteur")

SITE = "https://www.ffhandball.fr"
MAX_POULES = 12     # poules lues au plus par compétition (garde-fou)
MAX_JOURNEES = 40   # journées lues au plus par poule
MAX_ATTRIBUTS = 2_000_000  # caractères au plus pour un bloc JSON

# Noms FFHB -> noms déjà utilisés par l'appli (TheSportsDB), pour garder les mêmes fiches équipe et les mêmes suivis.
NOMS = {
    "AIX PROVENCE UNIVERSITE CLUB": "PAUC Handball", "CESSON RENNES METROPOLE": "Cesson Rennes MHB",
    "CHAMBERY SAVOIE MB": "Chambéry Savoie Handball", "CHARTRES METROPOLE": "C Chartres Métropole Handball",
    "DUNKERQUE GRAND LITTORAL": "Dunkerque Handball Grand Littoral", "HBC NANTES": "HBC Nantes",
    "LIMOGES": "Limoges Handball", "MONTPELLIER": "Montpellier Handball", "NIMES USAM GARD": "USAM Nîmes Gard",
    "PARIS SAINT-GERMAIN": "Paris Saint-Germain Handball", "SAINT RAPHAEL VAR": "Saint-Raphaël Var Handball",
    "SARAN LOIRET": "Saran Loiret HB", "SELESTAT ALSACE": "Sélestat Alsace Handball",
    "TOULOUSE FENIX": "Fenix Toulouse Handball", "TREMBLAY-EN-FRANCE": "Tremblay-en-France Handball",
}
# Sigles gardés en majuscules quand on remet un nom en forme (« GAP HANDBALL » -> « Gap Handball »).
SIGLES = {"AS", "US", "ES", "CO", "EP", "OGC", "JDA", "MB", "ASPTT", "SMUC", "ASBTP", "ASSM", "USAM", "PAUC", "AC",
          "OC", "AMSL", "APHB", "UC", "SA", "PSG", "HBC", "HB", "CS", "CCS", "SMH", "BVHC", "ICF", "ICM", "BDR"}
PETITS_MOTS = {"de", "du", "des", "la", "le", "les", "et", "en", "sur", "sous", "d", "l", "a"}

_BLOC = re.compile(r"<smartfire-component name=['\"]([a-z0-9-]{1,80})['\"] attributes=(\"[^\"]*\"|'[^']*')")
_SAISON = re.compile(r"/competitions/(saison-\d{4}-\d{4}-\d{1,4})/")
_LIGUE = re.compile(r"^[a-z0-9-]{1,80}$")
_JEUNES = re.compile(r"\b(U\d{2}|MOINS DE|SELECTION|INTERCOM|HANDFAUTEUIL|TOURNOI|TROPHEE)\b")


def slug(texte: str) -> str:
    """Comme le site : « NATIONALE 3 MASCULINE 2026-2027 » -> « nationale-3-masculine-2026-2027 »."""
    s = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def blocs(page: str) -> dict[str, list[dict]]:
    """Blocs JSON de la page, par nom de composant. Un bloc illisible est ignoré."""
    resultat: dict[str, list[dict]] = {}
    for m in _BLOC.finditer(page):
        brut = m.group(2)[1:-1]
        if len(brut) > MAX_ATTRIBUTS:
            continue
        try:
            valeur = json.loads(html.unescape(brut))
        except ValueError:
            continue
        if isinstance(valeur, dict):
            resultat.setdefault(m.group(1), []).append(valeur)
    return resultat


def liste(valeur) -> list:
    """Le site publie certaines listes en JSON, d'autres sous forme de texte Python (« [{'id': '1'}] »).
    ast.literal_eval ne lit que des valeurs (jamais de code) ; tout autre format donne une liste vide."""
    if isinstance(valeur, list):
        return valeur
    if not isinstance(valeur, str) or not valeur or len(valeur) > MAX_ATTRIBUTS:
        return []
    for lire in (json.loads, ast.literal_eval):
        try:
            v = lire(valeur)
        except (ValueError, SyntaxError, MemoryError, RecursionError):
            continue
        return v if isinstance(v, list) else []
    return []


def joli_nom(nom: str) -> str:
    """« HANDBALL CLUB EMBRUN » -> « Handball Club Embrun » ; noms connus ramenés à ceux de l'appli (NOMS)."""
    nom = re.sub(r"\s+", " ", nom or "").strip()
    if nom in NOMS:
        return NOMS[nom]
    mots = []
    for i, mot in enumerate(nom.split(" ")):
        propre = mot.strip(".()")
        if propre == "ST":
            mots.append(mot.replace("ST", "St"))
            continue
        if propre in SIGLES or "." in propre or any(c.isdigit() for c in mot) or (
                propre.isalpha() and not re.search(r"[AEIOUY]", propre)):
            mots.append(mot)
            continue
        morceaux = re.split(r"([-'’])", mot.lower())
        morceaux = [m if (m in PETITS_MOTS and (i or j)) else m[:1].upper() + m[1:]
                    for j, m in enumerate(morceaux)]
        mots.append("".join(morceaux))
    return " ".join(mots)


def _score(valeur):
    """Score entier, ou None (« PE », « FO » : pénalité ou forfait, sans score de match)."""
    if isinstance(valeur, int):
        return valeur
    if isinstance(valeur, str) and valeur.isdigit():
        return int(valeur)
    return None


def distance_km(a: dict, b: dict) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 6371 * 2 * math.asin(math.sqrt(h))


class FFHB(Fournisseur):
    nom = "ffhb"
    complet = True  # saison entière : TheSportsDB n'est plus sollicité pour ces compétitions
    delai = 1.0     # environ 300 pages par collecte : 5 minutes, une page par seconde au plus

    def __init__(self, *args, fixtures: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}
        self._pages: dict[str, tuple[str, str]] = {}
        self._saison: str | None = None
        self.sans_date = 0
        self._tableaux: dict[str, list[dict]] = {}  # compétition -> un tableau de classement par poule lue
        # Fournis par build.construire() : ville d'une équipe d'après son nom, villes connues, réglages.
        self.ville_de = lambda nom: None
        self.villes: list[dict] = []
        self.reglages: dict = {}

    # --- Lecture des pages -------------------------------------------------
    def _page(self, chemin: str) -> tuple[str, str]:
        """(contenu, adresse finale) d'une page du site ; mémorisée pendant la collecte."""
        if chemin not in self._pages:
            if self.hors_ligne:
                page = self.fixtures.get(f"ffhb:{chemin}")
                if not isinstance(page, str):
                    raise SourceIndisponible(f"{self.nom} : page absente des fausses données ({chemin})")
                final = self.fixtures.get(f"ffhb-redirection:{chemin}", SITE + chemin)
                self._pages[chemin] = (page, final)
            else:
                self._pages[chemin] = self.get_texte(SITE + chemin)
        return self._pages[chemin]

    def saison(self) -> str:
        """« saison-2026-2027-22 » : la saison en cours, d'après la redirection de /competitions/."""
        if self._saison is None:
            _, final = self._page("/competitions/")
            m = _SAISON.search(final)
            if not m:
                raise SourceIndisponible(f"{self.nom} : saison en cours introuvable")
            self._saison = m.group(1)
        return self._saison

    def _liste_competitions(self, regle: dict) -> list[dict]:
        type_ = regle.get("type")
        if type_ == "national":
            chemin = f"/competitions/{self.saison()}/national/"
        elif type_ == "regional" and _LIGUE.match(str(regle.get("ligue", ""))):
            chemin = f"/competitions/{self.saison()}/regional/?url_structure={regle['ligue']}"
        else:
            raise SourceIndisponible(f"{self.nom} : réglage ffhb invalide dans config.yaml")
        menu = blocs(self._page(chemin)[0]).get("competitions---competition-main-menu") or [{}]
        return [c for c in liste(menu[0].get("competitions")) if isinstance(c, dict)]

    def _trouver(self, regle: dict, genre: str) -> dict:
        cherche, contient = slug(str(regle.get("nom", ""))), slug(str(regle.get("contient", "")))
        sexe = {"hommes": "MASCULIN", "femmes": "FEMININ"}.get(genre)
        for c in self._liste_competitions(regle):
            libelle, ident = str(c.get("libelle", "")), str(c.get("ext_competitionId", ""))
            if (contient in slug(libelle) if contient else cherche and slug(libelle).startswith(cherche)) and ident.isdigit() and c.get("genre") in (sexe, None):
                return {"libelle": libelle, "id": ident}
        raise SourceIndisponible(f"{self.nom} : compétition « {regle.get('nom') or regle.get('contient')} » introuvable cette saison")

    # --- Zone locale ---------------------------------------------------------
    def _villes_locales(self) -> set[str]:
        zone = self.reglages.get("ffhb_zone") or {}
        par_nom = {v["nom"]: v for v in self.villes}
        centre = par_nom.get(zone.get("centre"))
        if not centre:
            return set()
        rayon = float(zone.get("rayon_km", 100))
        return {v["nom"] for v in self.villes if distance_km(centre, v) <= rayon}

    # --- Matchs --------------------------------------------------------------
    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        regle = competition.get("ffhb")
        if not isinstance(regle, dict):
            return []
        trouvee = self._trouver(regle, competition.get("genre", "hommes"))
        base = f"/competitions/{self.saison()}/{regle['type']}/{slug(trouvee['libelle'])}-{trouvee['id']}/"
        page = blocs(self._page(base)[0])
        selecteur = (page.get("competitions---poule-selector") or [{}])[0]
        poules = [p for p in liste(selecteur.get("poules")) if isinstance(p, dict)
                  and str(p.get("ext_pouleId", "")).isdigit()]
        if not poules:
            raise SourceIndisponible(f"{self.nom} : aucune poule lisible pour {competition['id']}")
        if competition.get("ffhb_local"):
            poules = self._poules_locales(page, poules, competition["id"])
        evenements: list[dict] = []
        self.sans_date = 0
        self._tableaux[competition["id"]] = []
        for poule in poules[:MAX_POULES]:
            evenements += self._matchs_poule(base, poule, competition)
        if self.sans_date:
            log.info("%s/%s : %d match(s) sans date pour l'instant (ignorés)", self.nom, competition["id"], self.sans_date)
        return evenements

    def _poules_locales(self, page: dict, poules: list[dict], comp_id: str) -> list[dict]:
        locales = self._villes_locales()
        equipes = liste(((page.get("competitions---calendar-button") or [{}])[0]).get("equipes"))
        gardees = {str(e.get("pouleId")) for e in equipes if isinstance(e, dict)
                   and self.ville_de(joli_nom(str(e.get("libelle", "")))) in locales}
        choisies = [p for p in poules if str(p.get("id")) in gardees]
        log.info("%s/%s : %d poule(s) avec un club de la zone locale sur %d", self.nom, comp_id, len(choisies),
                 len(poules))
        return choisies

    def _matchs_poule(self, base: str, poule: dict, competition: dict) -> list[dict]:
        journees = liste(poule.get("journees"))
        numeros = sorted({int(j["journee_numero"]) for j in journees
                          if isinstance(j, dict) and str(j.get("journee_numero", "")).isdigit()})
        resultat, tableau = [], None
        for numero in numeros[:MAX_JOURNEES]:
            chemin = f"{base}poule-{poule['ext_pouleId']}/journee-{numero}/"
            page = blocs(self._page(chemin)[0])
            liste_rencontres = (page.get("competitions---rencontre-list") or [{}])[0]
            tableau = tableau or self._tableau(page, poule)  # la page de chaque journée porte aussi le classement actuel de la poule
            for r in liste(liste_rencontres.get("rencontres")):
                if isinstance(r, dict):
                    match = self._match(r, competition)
                    if match:
                        resultat.append(match)
        if tableau:
            self._tableaux[competition["id"]].append(tableau)
        return resultat

    # --- Classement ----------------------------------------------------------
    @staticmethod
    def _tableau(page: dict, poule: dict) -> dict | None:
        """Classement d'une poule ; None si personne n'a joué ou si le bloc ne concerne pas cette poule."""
        lignes = []
        bloc = (page.get("competitions---mini-classement-or-ads") or [{}])[0]
        for l in liste(bloc.get("classements")):
            if not isinstance(l, dict) or str(l.get("pouleId")) != str(poule.get("id")):
                return None
            rang, points, v, n, d = (_score(l.get(k)) for k in ("place", "point", "gagne", "nul", "perdu"))
            nom = joli_nom(str(l.get("equipe_libelle") or ""))
            if not nom or None in (rang, points, v, n, d):
                return None  # une ligne illisible : pas de classement plutôt qu'un classement à trous
            lignes.append({"rang": rang, "nom": nom, "nation": None, "equipe": f"{v} V · {n} N · {d} D",
                           "joues": _score(l.get("joue")) or v + n + d, "points": points})
        if not any(l["joues"] for l in lignes):
            return None
        titre = re.sub(r"\s+", " ", str(poule.get("libelle") or "")).strip()
        return {"titre": titre.capitalize()[:60] if re.match(r"(?i)poule\b", titre) else "Saison régulière",
                "lignes": sorted(lignes, key=lambda l: l["rang"])}

    def classements(self, competition: dict) -> dict | None:
        """Classement de chaque poule lue par evenements() : aucune page de plus n'est demandée au site."""
        tableaux = self._tableaux.get(competition["id"])
        if not tableaux:
            return None
        m = re.match(r"saison-(\d{4}-\d{4})", self.saison())
        return {"competition_id": competition["id"], "saison": m.group(1), "tableaux": tableaux}

    def _match(self, r: dict, competition: dict) -> dict | None:
        dom, ext = str(r.get("equipe1Libelle") or ""), str(r.get("equipe2Libelle") or "")
        ident = str(r.get("ext_rencontreId") or r.get("id") or "")
        if not dom or not ext or not ident.isdigit() or _JEUNES.search(dom + " " + ext):
            return None
        debut = r.get("date")
        if not isinstance(debut, str) or not debut:
            self.sans_date += 1  # match pas encore programmé : il apparaîtra quand la ligue aura fixé la date
            return None
        bruts = (r.get("equipe1Score"), r.get("equipe2Score"))
        s_dom, s_ext = _score(bruts[0]), _score(bruts[1])
        joue = any(b not in (None, "") for b in bruts)
        statut = "termine" if joue else "a_venir"
        if not joue:
            d = lire_date(debut)
            if d and (self.maintenant - d).days >= 2:
                statut = "reporte"  # date passée depuis 2 jours, toujours sans score
        return {
            "id": f"ffhb:{ident}",
            "type": "match",
            "sport": "hand",
            "niveau": competition.get("niveau", "pro"),
            "genre": competition.get("genre", "hommes"),
            "competition": competition["nom"],
            "competition_id": competition["id"],
            "debut": debut,
            "domicile": joli_nom(dom),
            "exterieur": joli_nom(ext),
            "ville_domicile": None,
            "ville_exterieur": None,
            "lieu": None,
            "statut": statut,
            "score_domicile": s_dom if statut == "termine" else None,
            "score_exterieur": s_ext if statut == "termine" else None,
            "tv": [],
            "source": self.nom,
        }
