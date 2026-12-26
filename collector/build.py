"""Collecte toutes les sources, valide, fusionne et écrit app/data/ :

    index.json                  petit sommaire chargé en premier par l'appli
    sports/<sport>.json         matchs ou épreuves d'un sport (chargé seulement si affiché)
    analyses/<sport>.json       analyses des 3 derniers matchs (sports d'équipe)
    competitions/<id>.json      classements publiés par les sources (ex. F1)
    agenda/<id>.ics             un fichier de calendrier par événement à venir (« Ajouter à mon agenda »)
    agenda/equipes/<id>.ics     un calendrier par équipe, relu par le téléphone (« Suivre dans mon calendrier »)
    athletes/<sport>.json       athlètes des listes officielles (FIS, UCI, IBU, World Aquatics), chargés à la demande
    villes.json                 villes et coordonnées (GPS calculé sur le téléphone)


Usage :
    python collector/build.py             # collecte réelle (Internet)
    python collector/build.py --offline   # avec les réponses enregistrées de collector/tests/fixtures
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import sys
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import yaml

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))

import agenda  # noqa: E402
import analyse  # noqa: E402
from providers import pays  # noqa: E402
import validate  # noqa: E402
from providers.athletes_commun import fusionner  # noqa: E402
from providers.athletes_fis import AthletesFIS, AthletesFISFond  # noqa: E402
from providers.athletes_ibu import AthletesIBU  # noqa: E402
from providers.athletes_natation import AthletesNatation  # noqa: E402
from providers.athletes_uci import AthletesUCI  # noqa: E402
from providers.base import SourceIndisponible, lire_date  # noqa: E402
from providers.calendrier import Calendrier  # noqa: E402
from providers.precedent import Precedent  # noqa: E402
from providers.espn import ESPN  # noqa: E402
from providers.ffhb import FFHB  # noqa: E402
from providers.ffhg import FFHG  # noqa: E402
from providers.ihf import IHF  # noqa: E402
from providers.football_data import FootballData  # noqa: E402
from providers.ibu_biathlon import IBUBiathlon  # noqa: E402
from providers.uci_resultats import UCIResultats  # noqa: E402
from providers.fis_resultats import FISResultats  # noqa: E402
from providers.jolpica_f1 import JolpicaF1  # noqa: E402
from providers.world_aquatics import WorldAquatics  # noqa: E402
from providers.thesportsdb import TheSportsDB, est_sprint  # noqa: E402

SORTIE = ICI.parent / "app" / "data"
FIXTURES = ICI / "tests" / "fixtures"
log = logging.getLogger("collecteur")


def charger_yaml(nom: str):
    with open(ICI / nom, encoding="utf-8") as f:
        return yaml.safe_load(f)


def charger_fixtures() -> dict:
    data = {}
    for fichier in sorted(FIXTURES.glob("*.json")):
        with open(fichier, encoding="utf-8") as f:
            data.update(json.load(f))
    return data


class ResolveurVilles:
    """Retrouve la ville d'une équipe à partir de son nom (« Rapaces de Gap » -> Gap)."""

    def __init__(self, villes: list[dict]):
        self.motifs = []
        for v in villes:
            for alias in v.get("alias", []):
                motif = re.compile(r"(?<![a-z])" + re.escape(validate.sans_accents(alias)) + r"(?![a-z])")
                self.motifs.append((len(alias), motif, v["nom"]))
        self.motifs.sort(key=lambda t: -t[0])  # alias les plus longs d'abord

    def ville(self, equipe: str | None) -> str | None:
        if not equipe:
            return None
        nom = validate.sans_accents(equipe)
        for _, motif, ville in self.motifs:
            if motif.search(nom):
                return ville
        return None


# « F » seulement en fin de nom (« Gap Handball F ») : « F.C. Nantes » ne doit pas compter.
_FEMININ = re.compile(r"(?<![a-z])(feminin|feminine|feminines|feminins|dames|women|ladies)(?![a-z])|[\s-]f$")


def genre_equipe(nom: str | None) -> str | None:
    """« Gap Handball F », « ... Féminines » -> femmes ; sinon None (on garde le genre de la compétition)."""
    if nom and _FEMININ.search(validate.sans_accents(nom)):
        return "femmes"
    return None


JOURS_SEMAINE = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")


def chaines_evenement(diffuseurs: dict, comp_id: str, nom: str | None, debut: str) -> list[dict]:
    """Chaînes d'un match ou d'une épreuve, d'après tv/broadcasters.yaml : une chaîne limitée à un jour (« jour ») ou à
    certaines épreuves (« noms ») n'apparaît que là ; passé « jusqu_au », les droits redeviennent « à vérifier »."""
    try:
        quand = datetime.fromisoformat(str(debut).replace("Z", "+00:00"))
    except ValueError:
        return []  # date illisible : l'événement sera rejeté par validate.py
    # Sans heure publiée (minuit pile) ou sans fuseau, le jour est déjà le bon
    jour = quand.astimezone(ZoneInfo("Europe/Paris")) if quand.tzinfo and (quand.hour or quand.minute) else quand
    return [{"chaine": c.get("chaine"), "acces": c.get("acces", "inconnu"), "url": c.get("url"), "partiel": c.get("partiel") is True,
             "confirme": c.get("confirme") is True and f"{jour:%Y-%m-%d}" <= str(c.get("jusqu_au") or "")}
            for c in diffuseurs.get(comp_id) or []
            if c.get("jour") in (None, JOURS_SEMAINE[jour.weekday()]) and (not c.get("noms") or str(nom).split(" · ")[0] in c["noms"])]  # « Paris-Roubaix · Élite femmes »


def hotes_autorises(diffuseurs: dict) -> set[str]:
    """Seuls les sites listés dans tv/broadcasters.yaml peuvent apparaître comme liens."""
    return {validate.hote(c["url"]) for liste in diffuseurs.values() for c in liste or [] if c.get("url")}


def cles_doublon(e: dict) -> list[str]:
    """Clés qui identifient un même événement venu de deux sources différentes."""
    jour = e["debut"][:10]
    if e["type"] == "epreuve":
        # nom complet (pas validate.slug, coupé à 48 lettres : « Mondiaux … · Élite hommes » = « … · Espoirs hommes »)
        nom = re.sub(r"[^a-z0-9]+", "-", validate.sans_accents(e["nom"])).strip("-")
        cles = [f"id|{e['id']}", f"{e['competition_id']}|{e['genre']}|{e['discipline']}|{jour}|{nom}"]
        if validate.REGISTRE[e["sport"]].get("edf") == "pilotes":
            # Sport mécanique : une seule course par championnat et par semaine, même si deux sources
            # l'appellent différemment (« Grand Prix of France » / « Grand Prix de France »). Le Sprint du samedi compte à part.
            annee, semaine, _ = _date(e["debut"]).isocalendar()
            cles.append(f"{e['competition_id']}|{e['discipline']}|{annee}-S{semaine}" + ("|sprint" if est_sprint(e["nom"]) else ""))
        return cles
    dom = e["ville_domicile"] or validate.sans_accents(e["domicile"])
    ext = e["ville_exterieur"] or validate.sans_accents(e["exterieur"])
    cles = [f"{e['competition_id']}|{e['genre']}|{jour}|{dom}|{ext}"]
    if "France" in (e["domicile"], e["exterieur"]):  # une équipe de France ne joue pas deux fois le même jour dans la même compétition
        cles.append(f"{e['competition_id']}|{e['genre']}|{jour}|edf")
    return cles


def adversaire_a_connaitre(nom: str) -> bool:
    """« Hongrie ou Tunisie » : adversaire pas encore connu (saisie à la main), ce n'est pas une équipe qu'on peut suivre."""
    return " ou " in nom


def cle_annuelle(e: dict) -> str | None:
    """Même épreuve annoncée par deux sources à des dates un peu différentes (« Paris-Roubaix »). À n'utiliser qu'ENTRE deux
    sources : dans une même source, « Slalom hommes » revient dix fois par saison (défaut corrigé le 24/12/2026)."""
    if e["type"] != "epreuve":
        return None
    nom = re.sub(r"[^a-z0-9]+", "-", validate.sans_accents(e["nom"])).strip("-")
    return f"{e['competition_id']}|{e['genre']}|{nom}|{e['debut'][:4]}"


def _date(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


JOURS_PERIME = timedelta(days=3)  # un match « à venir » plus vieux que cela est écarté
CLASSEMENT_PERIME = timedelta(days=21)  # un classement repris de la publication précédente disparaît au bout de 3 semaines de panne


def _ajouter_classement(fournisseur, comp: dict, etiquette: str, classements: dict, en_panne: set, maintenant: datetime) -> int:
    """Demande le classement à une source ; renvoie 1 s'il est rejeté par la validation, sinon 0. Une panne ne bloque rien :
    la compétition est notée dans en_panne, et le dernier classement publié (avec sa date) est repris par Precedent."""
    try:
        brut = fournisseur.classements(comp)
    except SourceIndisponible as exc:
        log.warning("%s", exc)
        en_panne.add(comp["id"])
        return 0
    if not brut:
        return 0
    try:
        propre = validate.classement({"collecte_le": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"), **brut})
    except validate.DonneeInvalide as exc:
        log.warning("Classement rejeté (%s) : %s", etiquette, exc)
        en_panne.add(comp["id"])
        return 1
    if maintenant - _date(propre["collecte_le"]) <= CLASSEMENT_PERIME:
        classements[comp["id"]] = propre
    return 0


def construire(fournisseurs: list, config: dict, villes: list[dict], diffuseurs: dict,
               maintenant: datetime | None = None) -> dict:
    maintenant = maintenant or datetime.now(timezone.utc)
    resolveur = ResolveurVilles(villes)
    debut_fenetre = maintenant - timedelta(days=config["jours_resultats"])
    a_venir = config.get("jours_a_venir")  # None = aucune limite
    fin_fenetre = maintenant + timedelta(days=a_venir) if a_venir else None
    sites = hotes_autorises(diffuseurs)
    for fournisseur in fournisseurs:
        fournisseur.maintenant = maintenant
        if isinstance(fournisseur, FFHB):  # clubs locaux : ville d'une équipe et zone locale (config.yaml)
            fournisseur.ville_de, fournisseur.villes, fournisseur.reglages = resolveur.ville, villes, config

    etat_sources, evenements, vus, rejets, classements = [], [], set(), 0, {}
    vus_annee: dict[str, set[str]] = {}  # clé annuelle -> sources qui l'ont déjà donnée
    perimes = 0
    calendrier = next((f for f in fournisseurs if isinstance(f, Calendrier)), None)
    for f in fournisseurs:
        if calendrier and isinstance(f, TheSportsDB):  # moto : retrouver les courses passées que la source ne liste plus
            f.jours_de_course = {c["id"]: calendrier.jours_de_course(c["id"]) for c in config["competitions"] if c["sport"] == "moto"}
    classements_en_panne: set[str] = set()
    en_panne, fournies = set(), set()  # pour le filet « collecte précédente »
    principale_en_panne = set()  # la source « complète » a refusé : une source de secours ne donne souvent que quelques matchs
    completes = {}  # compétitions déjà fournies en entier par une source « complète » (ex. football-data)
    for fournisseur in fournisseurs:
        for comp in config["competitions"]:
            etiquette = f"{fournisseur.nom}/{comp['id']}"
            if isinstance(fournisseur, Precedent):
                fournisseur.a_reprendre = en_panne - fournies
                fournisseur.en_panne = en_panne | classements_en_panne
                # source de secours trop maigre : ses matchs (plus frais) passent d'abord, les autres sont repris de la publication précédente
                fournisseur.a_completer = {c: n for c, n in Counter(e["competition_id"] for e in evenements).items() if c in principale_en_panne}
            if isinstance(fournisseur, Calendrier):
                fournisseur.deja = {(e["competition_id"], e["debut"][:4]) for e in evenements}
            if comp["id"] in completes and not isinstance(fournisseur, Calendrier):
                if completes[comp["id"]]:  # une seule ligne dans le journal par compétition
                    log.info("%s sauté : compétition déjà fournie en entier par une autre source", etiquette)
                    completes[comp["id"]] = False
                if comp.get("classement") and comp["id"] not in classements:  # les matchs viennent d'ailleurs, le classement peut venir de cette source
                    rejets += _ajouter_classement(fournisseur, comp, etiquette, classements, classements_en_panne, maintenant)
                continue
            try:
                bruts = fournisseur.evenements(comp, a_venir, config["jours_resultats"])
            except SourceIndisponible as exc:
                log.warning("%s", exc)
                etat_sources.append({"source": etiquette, "ok": False})
                en_panne.add(comp["id"])
                if getattr(fournisseur, "complet", False):
                    principale_en_panne.add(comp["id"])
                continue
            if bruts:
                etat_sources.append({"source": etiquette, "ok": True, "nombre": len(bruts)})
                # une source qui n'a que la saison passée (hors fenêtre) n'a rien fourni : les suivantes restent consultées
                utile = any(d and d >= debut_fenetre for d in (lire_date(b.get("fin") or b.get("debut")) for b in bruts))
                if utile and not isinstance(fournisseur, (Calendrier, Precedent)):
                    fournies.add(comp["id"])
                if utile and getattr(fournisseur, "complet", False):
                    completes[comp["id"]] = True
            if comp.get("classement") and comp["id"] not in classements:
                rejets += _ajouter_classement(fournisseur, comp, etiquette, classements, classements_en_panne, maintenant)
            doubles = 0
            for brut in bruts:
                try:
                    brut = dict(brut)
                    if brut.get("type") == "epreuve":
                        brut["genre"] = brut.get("genre") or comp.get("genre")
                    else:
                        brut["ville_domicile"] = brut.get("ville_domicile") or resolveur.ville(brut.get("domicile"))
                        brut["ville_exterieur"] = brut.get("ville_exterieur") or resolveur.ville(brut.get("exterieur"))
                        brut["genre"] = (genre_equipe(brut.get("domicile")) or genre_equipe(brut.get("exterieur"))
                                         or brut.get("genre") or comp.get("genre"))
                    # Toujours recalculées : un événement repris de la collecte précédente aurait sinon ses anciennes chaînes
                    brut["tv"] = chaines_evenement(diffuseurs, comp["id"], brut.get("nom"), brut.get("debut"))
                    e = validate.evenement(brut, sites)
                    if calendrier and fournisseur is not calendrier and validate.REGISTRE[e["sport"]].get("edf") == "pilotes":
                        # noms français et villes de nos calendriers, seulement après le contrôle de ce qu'a envoyé la source
                        e = validate.evenement(calendrier.habiller(e), sites)
                except validate.DonneeInvalide as exc:
                    rejets += 1
                    log.warning("Événement rejeté (%s) : %s", etiquette, exc)
                    continue
                marquer_equipe_de_france(e)
                # Une épreuve de plusieurs jours compte jusqu'à sa fin.
                if _date(e.get("fin") or e["debut"]) < debut_fenetre or (fin_fenetre and _date(e["debut"]) > fin_fenetre):
                    continue
                if e["type"] == "match" and e["statut"] == "a_venir" and _date(e["debut"]) < maintenant - JOURS_PERIME:
                    perimes += 1  # « à venir » depuis plus de 3 jours : la source n'a jamais publié le score
                    continue
                cles, annuelle = cles_doublon(e), cle_annuelle(e)
                if any(c in vus for c in cles) or (annuelle and vus_annee.get(annuelle, set()) - {e["source"]}):
                    doubles += 1
                    continue
                vus.update(cles)
                if annuelle:
                    vus_annee.setdefault(annuelle, set()).add(e["source"])
                evenements.append(e)
            if doubles:  # écrit dans le journal : un filtre trop sévère se voit
                log.info("%s : %d événements sur %d écartés, déjà donnés", etiquette, doubles, len(bruts))

    if perimes:
        log.info("%d matchs « à venir » dont la date est passée depuis plus de 3 jours écartés", perimes)
    evenements.sort(key=lambda e: e["debut"])
    renommees = numeroter_reserves(evenements, config["competitions"], classements)
    if renommees:
        log.info("%d équipes réserves renommées (« … 2 ») pour ne pas les mélanger avec l'équipe 1", renommees)
    matchs = [e for e in evenements if e["type"] == "match"]
    return {
        "genere_le": maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "sources": etat_sources,
        "rejets": rejets,
        "evenements": evenements,
        "analyses": analyse.analyser(matchs),
        "classements": classements,
    }


def _ecrire_json(chemin: Path, contenu) -> int:
    """Écrit un JSON compact et renvoie sa taille en octets."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    texte = json.dumps(contenu, ensure_ascii=False, separators=(",", ":"))
    chemin.write_text(texte, encoding="utf-8")
    return len(texte.encode("utf-8"))


def id_equipe(sport: str, nom: str, genre: str | None) -> str:
    """Identifiant d'une équipe : « foot:marseille » (hommes), « foot:marseille-f » (femmes).

    Les clubs ont souvent le même nom pour leurs équipes masculine et féminine : sans ce suffixe, suivre l'OM
    montrait aussi les matchs de l'OM féminin. Même règle dans l'appli (app/js/modele.js, idEquipe)."""
    return f"{sport}:{validate.slug(nom)}" + ("-f" if genre == "femmes" else "")


_FINIT_PAR_NUMERO = re.compile(r"\s\d{1,2}$")


def numeroter_reserves(evenements: list[dict], competitions: list[dict], classements: dict | None = None) -> int:
    """Hand amateur (FFHB) : un club qui joue dans deux championnats du même genre y a deux équipes (l'équipe 1 et la
    réserve), mais la FFHB leur donne le même nom. L'équipe du championnat le plus haut (premier dans config.yaml) garde
    le nom ; les autres deviennent « Gap Handball 2 », « … 3 », dans les matchs comme dans les classements. Renvoie le nombre d'équipes renommées."""
    ordre = {c["id"]: i for i, c in enumerate(competitions)}
    niveaux: dict[tuple, set] = {}
    for e in evenements:
        if e["type"] == "match" and e["source"] == "ffhb":
            for nom in (e["domicile"], e["exterieur"]):
                if not _FINIT_PAR_NUMERO.search(nom):
                    niveaux.setdefault((e["sport"], e["genre"], nom), set()).add(e["competition_id"])
    noms = {}
    for (sport, genre, nom), comps in niveaux.items():
        for rang, comp in enumerate(sorted(comps, key=lambda c: ordre.get(c, 999))):
            if rang:
                noms[(sport, genre, nom, comp)] = f"{nom} {rang + 1}"
    for e in evenements:
        if e["type"] == "match" and e["source"] == "ffhb":
            for cote in ("domicile", "exterieur"):
                e[cote] = noms.get((e["sport"], e["genre"], e[cote], e["competition_id"]), e[cote])
    for (_, _, nom, comp), nouveau in noms.items():
        for t in ((classements or {}).get(comp) or {}).get("tableaux", []):
            for l in t["lignes"]:
                if l["nom"] == nom:
                    l["nom"] = nouveau
    return len(noms)


def equipes_connues(evenements: list[dict]) -> list[dict]:
    equipes = {}
    for e in evenements:
        if e["type"] != "match":
            continue
        for nom, ville in ((e["domicile"], e["ville_domicile"]), (e["exterieur"], e["ville_exterieur"])):
            if nom == "France" or adversaire_a_connaitre(nom):  # les équipes de France ont leur propre liste (equipes_de_france)
                continue
            ident = id_equipe(e["sport"], nom, e["genre"])
            equipes.setdefault(ident, {"id": ident, "nom": nom, "sport": e["sport"], "ville": ville,
                                       "genre": e["genre"]})
    return sorted(equipes.values(), key=lambda x: (x["sport"], x["nom"]))


def matchs_par_equipe(evenements: list[dict]) -> dict[str, tuple[str, list[dict]]]:
    """{identifiant: (nom du calendrier, matchs)} : clubs, sélections et équipes de France, avec les mêmes identifiants que
    les favoris de l'appli. Sert à « Suivre dans mon calendrier »."""
    equipes: dict[str, tuple[str, list[dict]]] = {}
    for e in evenements:
        if e["type"] != "match":
            continue
        for nom in {e["domicile"], e["exterieur"]}:
            if adversaire_a_connaitre(nom):
                continue
            if nom == "France":
                ident, titre = e.get("edf"), f"France, {validate.REGISTRE[e['sport']]['nom'].lower()}"
            else:
                ident, titre = id_equipe(e["sport"], nom, e["genre"]), nom
            if ident:
                equipes.setdefault(ident, (titre + (" (femmes)" if e["genre"] == "femmes" else ""), []))[1].append(e)
    return equipes


# --- Équipes de France ------------------------------------------------------
# Noms sous lesquels les sources publient l'équipe de France (hommes ou femmes).
NOMS_FRANCE = {"france", "equipe de france", "france xv", "xv de france", "france women", "france femmes",
               "france feminine", "france f", "france w", "france u21"}
CODE_GENRE = {"hommes": "h", "femmes": "f", "mixte": "m"}


def est_france(nom: str) -> bool:
    """Vrai pour l'équipe de France A (pas les sélections de jeunes)."""
    n = validate.sans_accents(nom).lower().replace("-", " ").replace("é", "e").strip()
    return n in NOMS_FRANCE and "u21" not in n


def marquer_equipe_de_france(e: dict) -> None:
    """Ajoute e["edf"] = "edf-<sport>-<h|f>" à un match de l'équipe de France, et uniformise son nom
    (« France Women » -> « France » : le genre est déjà dans le champ genre)."""
    if e["type"] != "match":
        return
    cotes = [c for c in ("domicile", "exterieur") if est_france(e[c])]
    if not cotes:
        return
    e["edf"] = f"edf-{e['sport']}-{CODE_GENRE[e['genre']]}"
    for cote in ("domicile", "exterieur"):
        # « France Women » -> « France » ; l'adversaire en français (« Netherlands » -> « Pays-Bas »)
        e[cote] = "France" if cote in cotes else pays.nom_selection(e[cote])


def equipes_de_france(evenements: list[dict]) -> list[dict]:
    """Toutes les équipes de France qu'on peut suivre : Hommes et Femmes pour chaque sport,
    « pilotes français » pour le sport automobile. Pour un sport individuel, suivre l'équipe
    de France = suivre tous les Français engagés (l'appli lit les résultats « francais »)."""
    liste = []
    for sport_id, sport in validate.REGISTRE.items():
        if sport.get("phase", 1) != 1:
            continue
        genres = ["m"] if sport.get("edf") == "pilotes" else ["h", "f"]
        for g in genres:
            ident = f"edf-{sport_id}-{g}"
            if sport["type"] == "equipe":
                nb = sum(1 for e in evenements if e.get("edf") == ident)
            else:
                genre = {"h": "hommes", "f": "femmes", "m": "mixte"}[g]
                nb = sum(1 for e in evenements if e["sport"] == sport_id and e["genre"] in (genre, "mixte"))
            liste.append({"id": ident, "sport": sport_id, "genre": g, "nombre": nb})
    return liste


def athletes_connus(evenements: list[dict], classements: dict) -> list[dict]:
    athletes = {}

    def ajouter(sport, p):
        if p and p.get("nom") and not pays.est_nation(p["nom"]):  # « France » ou « Suède 1 » dans un relais est une équipe, pas un athlète
            ident = f"{sport}:{validate.slug(p['nom'])}"
            athletes.setdefault(ident, {"id": ident, "nom": p["nom"], "sport": sport, "nation": p.get("nation")})

    for e in evenements:
        r = e.get("resultat") if e["type"] == "epreuve" else None
        if r:
            for p in r["podium"] + r["francais"] + ([r["leader"]] if r["leader"] else []):
                ajouter(e["sport"], p)
    for comp_id, c in classements.items():
        sport = "f1" if comp_id == "f1" else None
        if sport:
            for ligne in c["tableaux"][0]["lignes"] if c["tableaux"] else []:
                ajouter(sport, ligne)
    return sorted(athletes.values(), key=lambda x: (x["sport"], x["nom"]))


# Source d'une liste officielle -> sports qu'elle remplit (une source peut en remplir plusieurs).
SPORTS_DES_SOURCES_ATHLETES = {"fis": ("ski_alpin",), "fis_fond": ("ski_nordique",), "ibu": ("biathlon",),
                               "uci": ("cyclisme_route", "cyclocross", "vtt"), "natation": ("natation",)}
# Sports sans liste officielle des étrangers (biathlon : Français seulement ; saut et combiné : aucune liste) :
# les athlètes classés dans les 30 premiers d'une course de la saison peuvent être suivis.
SPORTS_ATHLETES_DES_RESULTATS = {"biathlon", "ski_nordique"}
TAILLE_MAX_PRECEDENT_ATHLETES = 5_000_000


def athletes_precedents(dossier: str | Path | None, sport: str) -> tuple[list[dict], datetime | None]:
    """Athlètes publiés la fois précédente pour un sport, et leur date de collecte (filet, et relecture une fois par jour)."""
    fichier = Path(dossier) / "athletes" / f"{sport}.json" if dossier else None
    if not fichier or not fichier.is_file() or fichier.stat().st_size > TAILLE_MAX_PRECEDENT_ATHLETES:
        return [], None
    try:
        data = json.loads(fichier.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        log.warning("precedent : athletes/%s.json illisible, ignoré", sport)
        return [], None
    liste = data.get("athletes") if isinstance(data, dict) else None
    try:
        quand = datetime.fromisoformat(validate.date_utc(data.get("collecte_le")).replace("Z", "+00:00"))
    except (validate.DonneeInvalide, AttributeError, ValueError):
        quand = None
    return ([a for a in liste if isinstance(a, dict)] if isinstance(liste, list) else []), quand


def collecter_athletes(sources: list, reglages: dict | None, maintenant: datetime | None = None,
                       precedent: str | Path | None = None) -> dict:
    """Lit les listes officielles d'athlètes, valide chaque ligne (champs fermés), fusionne les doublons.
    Renvoie {"par_sport": {sport: [athlète…]}, "sources": [...], "rejets": n}."""
    reglages = reglages or {}
    maintenant = maintenant or datetime.now(timezone.utc)
    bruts, etat, rejets, en_panne = [], [], 0, set()
    collecte_le: dict[str, str] = {}  # sport -> date de la lecture des listes officielles
    # Les listes officielles changent peu : relues une fois par jour (`relire_heures`) ; entre deux, la liste publiée
    # la fois précédente est reprise (et revalidée). Sans fichier précédent, tout est relu.
    relire = timedelta(hours=float(reglages.get("relire_heures", 24)))
    recents = {}
    for sport in sorted({sp for s in sources for sp in SPORTS_DES_SOURCES_ATHLETES.get(s.nom, ())}):
        liste, quand = athletes_precedents(precedent, sport)
        if liste and quand and maintenant - quand < relire:
            recents[sport] = liste
            collecte_le[sport] = quand.strftime("%Y-%m-%dT%H:%M:%SZ")
    for sport, liste in recents.items():
        log.info("athlètes de %s : liste du %s reprise (relue une fois par jour)", sport, collecte_le[sport])
        bruts.append([{**a, "sport": sport} for a in liste])
        etat.append({"source": f"precedent/athletes-{sport}", "ok": True, "nombre": len(liste)})
    for source in sources:
        sports_source = SPORTS_DES_SOURCES_ATHLETES.get(source.nom, ())
        if sports_source and all(sp in recents for sp in sports_source):
            continue
        source.maintenant = maintenant
        try:
            lignes = source.athletes(reglages)
            etat.append({"source": f"{source.nom}/athletes", "ok": True, "nombre": len(lignes)})
        except SourceIndisponible as exc:
            log.warning("%s", exc)
            etat.append({"source": f"{source.nom}/athletes", "ok": False})
            en_panne.update(sp for sp in sports_source if sp not in recents)
            continue
        # une liste déjà reprise ne doit pas être doublée par la lecture du jour (même source, autre sport)
        bruts.append([l for l in lignes if not (isinstance(l, dict) and l.get("sport") in recents)])
        for sport in sports_source:
            if sport not in recents:
                collecte_le.setdefault(sport, maintenant.strftime("%Y-%m-%dT%H:%M:%SZ"))
    for sport in sorted(en_panne):
        repris, quand = athletes_precedents(precedent, sport)
        if repris:
            if quand:  # la liste reprise garde sa date : elle sera relue dès que la source répondra
                collecte_le[sport] = min(collecte_le.get(sport, "9"), quand.strftime("%Y-%m-%dT%H:%M:%SZ"))
            log.warning("precedent : %d athlètes de %s repris de la publication précédente", len(repris), sport)
            bruts.append([{**a, "sport": sport} for a in repris])
    valides = []
    for liste in bruts:
        propres = []
        for brut in liste:
            try:
                propres.append(validate.athlete(brut))
            except validate.DonneeInvalide as exc:
                rejets += 1
                log.debug("Athlète rejeté : %s", exc)
        valides.append(propres)
    par_sport: dict[str, list[dict]] = {}
    ids: dict[str, str] = {}  # id -> nation (homonymes de nations différentes : id complété par la nation)
    for a in fusionner(*valides):
        if a["id"] in ids and ids[a["id"]] != a["nation"]:
            a["id"] = f"{a['id']}-{a['nation'].lower()}"
        if a["id"] in ids:
            continue
        ids[a["id"]] = a["nation"]
        par_sport.setdefault(a["sport"], []).append(a)
    for liste in par_sport.values():
        liste.sort(key=lambda a: (a["nation"] != "FRA", a["niveau"] != "international", a["nom"]))
    if rejets:
        log.warning("%d athlètes rejetés par la validation", rejets)
    return {"par_sport": par_sport, "collecte_le": collecte_le, "sources": etat, "rejets": rejets}


def ajouter_athletes_des_resultats(par_sport: dict[str, list[dict]], evenements: list[dict], classements: dict | None = None,
                                   competitions: list[dict] | None = None) -> int:
    """Biathlon, saut, combiné : pas de liste officielle des étrangers. Les athlètes classés dans les 30 premiers d'une
    course individuelle de la saison, et ceux du classement général d'une Coupe du monde, rejoignent la liste du sport (fichier athletes/<sport>.json, chargé à la demande).
    Revalidés comme toute donnée ; un athlète déjà connu (liste officielle) n'est pas doublé."""
    lots = []  # (sport, genre, discipline, lignes)
    for e in evenements:
        r = e.get("resultat") if e["type"] == "epreuve" else None
        nom_course = validate.sans_accents(e.get("nom", "")).lower()
        if (not r or e["sport"] not in SPORTS_ATHLETES_DES_RESULTATS or e["genre"] not in ("hommes", "femmes")
                or "relais" in nom_course or "equipes" in nom_course):
            continue
        lots.append((e["sport"], e["genre"], e["discipline"], r.get("classement") or []))
    for c in competitions or []:
        if c["sport"] in SPORTS_ATHLETES_DES_RESULTATS:
            for t in ((classements or {}).get(c["id"]) or {}).get("tableaux", []):
                if t["titre"] in ("Femmes", "Hommes"):
                    lots.append((c["sport"], t["titre"].lower(), c["discipline"], t["lignes"]))
    ajoutes = 0
    for sport, genre, discipline, lignes in lots:
        liste = par_sport.setdefault(sport, [])
        connus = {a["id"] for a in liste}
        for ligne in lignes:
            try:
                a = validate.athlete({"sport": sport, "nom": ligne.get("nom"), "nation": ligne.get("nation"),
                                      "genre": genre, "categorie": "senior", "niveau": "international",
                                      "disciplines": [discipline]})
            except validate.DonneeInvalide:
                continue
            if a["id"] not in connus:
                connus.add(a["id"])
                liste.append(a)
                ajoutes += 1
    for liste in par_sport.values():
        liste.sort(key=lambda a: (a["nation"] != "FRA", a["niveau"] != "international", a["nom"]))
    return ajoutes


def sources_athletes_par_defaut(hors_ligne: bool = False, fixtures: dict | None = None) -> list:
    return [AthletesFIS(hors_ligne=hors_ligne, fixtures=fixtures), AthletesFISFond(hors_ligne=hors_ligne, fixtures=fixtures),
            AthletesIBU(hors_ligne=hors_ligne, fixtures=fixtures),
            AthletesUCI(hors_ligne=hors_ligne, fixtures=fixtures), AthletesNatation(hors_ligne=hors_ligne, fixtures=fixtures)]


def clubs_valides(clubs_bruts, villes: list[dict]) -> list[dict]:
    """Clubs de clubs.yaml, validés un par un (un club invalide est rejeté et noté dans le journal)."""
    connues = {v["nom"] for v in villes}
    clubs = []
    for brut in clubs_bruts or []:
        try:
            clubs.append(validate.club(brut, connues))
        except validate.DonneeInvalide as exc:
            log.warning("Club rejeté (clubs.yaml) : %s", exc)
    return clubs


def ecrire(donnees: dict, villes: list[dict], config: dict, dossier: Path = SORTIE,
           clubs: list[dict] | None = None) -> dict:
    """Écrit tous les fichiers de app/data et renvoie le contenu de index.json."""
    genere = donnees["genere_le"]
    athletes = donnees.setdefault("athletes", {})
    ajouter_athletes_des_resultats(athletes.setdefault("par_sport", {}), donnees["evenements"], donnees["classements"], config["competitions"])
    for ancien in ("matchs.json", "analyses.json"):  # ancien format (un seul gros fichier)
        (dossier / ancien).unlink(missing_ok=True)
    for sous_dossier in ("sports", "analyses", "athletes"):  # sports disparus (ex. « ski » et « cyclisme », étape 13)
        for f in (dossier / sous_dossier).glob("*.json") if (dossier / sous_dossier).is_dir() else []:
            if f.stem not in validate.REGISTRE:
                f.unlink()
    sports_index = []
    for sport_id, sport in validate.REGISTRE.items():
        evts = [e for e in donnees["evenements"] if e["sport"] == sport_id]
        octets = _ecrire_json(dossier / "sports" / f"{sport_id}.json",
                              {"genere_le": genere, "sport": sport_id, "evenements": evts})
        entree = {k: sport[k] for k in ("id", "nom", "icone", "type", "lieu", "defaut", "phase", "famille")}
        entree.update({"fichier": f"sports/{sport_id}.json", "nombre": len(evts), "octets": octets})
        athletes = (donnees.get("athletes") or {}).get("par_sport", {}).get(sport_id) or []
        if athletes:
            collecte = (donnees.get("athletes") or {}).get("collecte_le", {}).get(sport_id, genere)
            _ecrire_json(dossier / "athletes" / f"{sport_id}.json", {"genere_le": genere, "collecte_le": collecte,
                                                                      "sport": sport_id, "athletes": athletes})
            entree.update({"athletes": f"athletes/{sport_id}.json", "nombre_athletes": len(athletes)})
        else:
            (dossier / "athletes" / f"{sport_id}.json").unlink(missing_ok=True)
        if sport["type"] == "equipe":
            analyses = [a for a in donnees["analyses"] if a["sport"] == sport_id]
            _ecrire_json(dossier / "analyses" / f"{sport_id}.json", {"genere_le": genere, "analyses": analyses})
            entree["analyses"] = f"analyses/{sport_id}.json"
        sports_index.append(entree)
    for comp_id, classement in donnees["classements"].items():
        _ecrire_json(dossier / "competitions" / f"{comp_id}.json", {"genere_le": genere, **classement})
    index = {
        "genere_le": genere,
        "agenda": agenda.ecrire(donnees["evenements"], genere, dossier / "agenda"),  # « Ajouter à mon agenda » : agenda/<id>.ics
        "agenda_equipes": agenda.ecrire_equipes(matchs_par_equipe(donnees["evenements"]), genere,  # « Suivre dans mon calendrier »
                                                dossier / "agenda" / "equipes"),
        "familles": [{"id": f["id"], "nom": f["nom"], "nom_court": f.get("nom_court", f["nom"]), "icone": f["icone"]}
                     for f in validate.FAMILLES.values()],
        "sports": sports_index,
        "competitions": [{"id": c["id"], "nom": c["nom"], "sport": c["sport"], "genre": c.get("genre"),
                          "type": c.get("type", "match"),
                          "classement": f"competitions/{c['id']}.json" if c["id"] in donnees["classements"] else None}
                         for c in config["competitions"]],
        "equipes": equipes_connues(donnees["evenements"]),
        "equipes_de_france": equipes_de_france(donnees["evenements"]),
        "athletes": athletes_connus(donnees["evenements"], donnees["classements"]),
        "clubs": clubs_valides(charger_yaml("clubs.yaml") if clubs is None else clubs, villes),
        "sources": donnees["sources"] + (donnees.get("athletes") or {}).get("sources", []),
        "rejets": donnees["rejets"] + (donnees.get("athletes") or {}).get("rejets", 0),
    }
    _ecrire_json(dossier / "index.json", index)
    _ecrire_json(dossier / "villes.json", [{"nom": v["nom"], "lat": v["lat"], "lon": v["lon"]} for v in villes])
    return index


def fournisseurs_par_defaut(hors_ligne: bool = False, fixtures: dict | None = None, precedent: str | None = None) -> list:
    """Ordre important : sources en ligne d'abord, puis la collecte précédente (si une source est en panne),
    puis le calendrier de référence en dernier (filet)."""
    return [
        FootballData(hors_ligne=hors_ligne, fixtures=fixtures),  # complète : passe avant TheSportsDB
        ESPN(hors_ligne=hors_ligne, fixtures=fixtures),  # complète aussi (foot et rugby) : secours de TheSportsDB
        FFHB(hors_ligne=hors_ligne, fixtures=fixtures),  # complète (hand pro et clubs locaux, site officiel)
        FFHG(hors_ligne=hors_ligne, fixtures=fixtures),  # complète (hockey, site officiel de la fédération)
        IHF(hors_ligne=hors_ligne, fixtures=fixtures),  # complète (Mondial de hand, site officiel de l'IHF)
        TheSportsDB(hors_ligne=hors_ligne, fixtures=fixtures, precedent=precedent),
        JolpicaF1(hors_ligne=hors_ligne, fixtures=fixtures),
        IBUBiathlon(hors_ligne=hors_ligne, fixtures=fixtures),
        UCIResultats(hors_ligne=hors_ligne, fixtures=fixtures, precedent=precedent),  # cyclisme : site officiel de l'UCI
        FISResultats(hors_ligne=hors_ligne, fixtures=fixtures, precedent=precedent),  # ski alpin et nordique : FIS
        WorldAquatics(hors_ligne=hors_ligne, fixtures=fixtures, precedent=precedent),  # natation : grands championnats
        Precedent(precedent),
        Calendrier(),
    ]


# Les fausses données sont datées de la semaine du 19/12/2026 : sans date fixe, elles vieillissent et sortent de la fenêtre.
DATE_HORS_LIGNE = "2026-12-22T12:00:00Z"  # un match du 19/12 sans score y est « reporté », comme l'attend outils/verifier_appli.js


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--offline", action="store_true", help="utiliser les réponses enregistrées (sans Internet)")
    p.add_argument("--maintenant", help="date de référence ISO (tests), ex. 2026-12-16T12:00:00Z")
    p.add_argument("--precedent", help="dossier des données publiées la fois précédente (filet si une source est en panne)")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    config = charger_yaml("config.yaml")
    villes = charger_yaml("cities.yaml")
    diffuseurs = charger_yaml("tv/broadcasters.yaml")
    fixtures = charger_fixtures() if args.offline else None

    fournisseurs = fournisseurs_par_defaut(args.offline, fixtures, args.precedent)
    reference = args.maintenant or (DATE_HORS_LIGNE if args.offline else None)
    maintenant = None
    if reference:
        maintenant = datetime.fromisoformat(validate.date_utc(reference).replace("Z", "+00:00"))
    donnees = construire(fournisseurs, config, villes, diffuseurs, maintenant)
    donnees["athletes"] = collecter_athletes(sources_athletes_par_defaut(args.offline, fixtures), config.get("athletes"),
                                             maintenant, args.precedent)
    ecrire(donnees, villes, config)
    log.info("athlètes : %s", ", ".join(f"{k}={len(v)}" for k, v in donnees["athletes"]["par_sport"].items()) or "aucun")
    log.info("%d événements écrits, %d analyses, %d rejetés, sources : %s", len(donnees["evenements"]),
             len(donnees["analyses"]), donnees["rejets"],
             ", ".join(f"{s['source']}={'ok' if s['ok'] else 'KO'}" for s in donnees["sources"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
