"""Validation et nettoyage de toutes les données venant de l'extérieur.

Règle du projet : toute donnée externe est considérée comme hostile. Un match qui ne
respecte pas le schéma est rejeté (et journalisé), il n'est jamais « réparé » en silence.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import yaml


def _charger_registre() -> tuple[dict, dict]:
    """Le registre collector/sports.yaml fixe les sports (disciplines, catégories autorisées) et leurs familles."""
    with open(Path(__file__).resolve().parent / "sports.yaml", encoding="utf-8") as f:
        brut = yaml.safe_load(f)
    sports = {s["id"]: s for s in brut["sports"]}
    familles = {fam["id"]: fam for fam in brut["familles"]}
    for fam in familles.values():  # liste fermée : une erreur de saisie dans le registre arrête la collecte
        if fam["icone"] not in sports:
            raise ValueError(f"famille {fam['id']} : icône {fam['icone']} n'est pas un sport")
    for s in sports.values():
        if s["famille"] not in familles:
            raise ValueError(f"sport {s['id']} : famille inconnue {s['famille']}")
    return sports, familles


REGISTRE, FAMILLES = _charger_registre()
SPORTS = set(REGISTRE)
SPORTS_EQUIPE = {i for i, s in REGISTRE.items() if s["type"] == "equipe"}
SPORTS_INDIVIDUELS = SPORTS - SPORTS_EQUIPE
NIVEAUX = {"pro", "amateur"}
STATUTS = {"a_venir", "en_cours", "termine", "reporte", "annule"}
ACCES_TV = {"gratuit", "payant", "inconnu"}
GENRES_MATCH = {"hommes", "femmes"}
GENRES = GENRES_MATCH | {"mixte"}  # mixte : sport automobile, relais mixtes…
MAX_CHAINES = 6
MAX_ETAPES = 30
MAX_FRANCAIS = 30
MAX_CLASSEMENT = 30
MAX_RANG = 300
MAX_TABLEAUX = 12  # tableaux d'un classement (poules, hommes et femmes)
_PAYS_OK = re.compile(r"^[A-Z]{3}$")

MAX_TEXTE = 80
MAX_ID = 64
_CONTROLE = re.compile(r"[\x00-\x1f\x7f]")
_ID_OK = re.compile(r"^[a-z0-9_.:-]{1,64}$")


class DonneeInvalide(ValueError):
    """Levée quand un enregistrement ne respecte pas le schéma."""


def texte(valeur, champ: str, obligatoire: bool = True, max_len: int = MAX_TEXTE) -> str | None:
    """Renvoie un texte propre, ou lève DonneeInvalide.

    - refuse tout HTML (< ou >) : on ne tente pas de le nettoyer ;
    - supprime les caractères de contrôle et normalise les espaces ;
    - limite la longueur.
    """
    if valeur is None or (isinstance(valeur, str) and not valeur.strip()):
        if obligatoire:
            raise DonneeInvalide(f"{champ} manquant")
        return None
    if not isinstance(valeur, (str, int, float)) or isinstance(valeur, bool):
        raise DonneeInvalide(f"{champ} : type inattendu")
    s = unicodedata.normalize("NFC", str(valeur))
    if "<" in s or ">" in s:
        raise DonneeInvalide(f"{champ} : contient du HTML")
    s = _CONTROLE.sub(" ", s)
    s = " ".join(s.split())
    if len(s) > max_len:
        raise DonneeInvalide(f"{champ} : trop long ({len(s)} caractères)")
    return s


def score(valeur, champ: str) -> int | None:
    if valeur is None or valeur == "":
        return None
    try:
        n = int(str(valeur).strip())
    except ValueError as exc:
        raise DonneeInvalide(f"{champ} : score non numérique") from exc
    if not 0 <= n <= 99:
        raise DonneeInvalide(f"{champ} : score hors limites")
    return n


def date_utc(valeur, champ: str = "debut") -> str:
    """Accepte une date ISO 8601 et renvoie 'AAAA-MM-JJTHH:MM:SSZ' en UTC."""
    if not isinstance(valeur, str) or len(valeur) > 40:
        raise DonneeInvalide(f"{champ} : date absente ou invalide")
    s = valeur.strip().replace(" ", "T")
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        d = datetime.fromisoformat(s)
    except ValueError as exc:
        raise DonneeInvalide(f"{champ} : date illisible") from exc
    if d.tzinfo is None:
        d = d.replace(tzinfo=timezone.utc)
    d = d.astimezone(timezone.utc)
    if not 2000 <= d.year <= 2100:
        raise DonneeInvalide(f"{champ} : année improbable")
    return d.strftime("%Y-%m-%dT%H:%M:%SZ")


def enum(valeur, autorisees: set[str], champ: str) -> str:
    if valeur not in autorisees:
        raise DonneeInvalide(f"{champ} : valeur non autorisée")
    return valeur


def identifiant(valeur, champ: str = "id") -> str:
    s = str(valeur or "").strip().lower()
    if not _ID_OK.match(s):
        raise DonneeInvalide(f"{champ} : identifiant invalide")
    return s


def url_https(valeur, champ: str) -> str | None:
    """Seuls les liens https:// sont acceptés (jamais javascript:, data:, http:)."""
    if valeur in (None, ""):
        return None
    s = texte(valeur, champ, max_len=200)
    if not re.match(r"^https://[A-Za-z0-9.-]+\.[A-Za-z]{2,}(/[A-Za-z0-9._~%/?#=&+@-]*)?$", s):
        raise DonneeInvalide(f"{champ} : lien non https ou mal formé")
    return s


def hote(url: str) -> str:
    return url.split("/")[2].lower()


def chaines(tv, hotes_autorises: set[str] | None = None) -> list[dict]:
    """Valide la liste des chaînes d'un match. Un lien doit être en https et, si une liste
    de sites autorisés est donnée, pointer vers l'un d'eux (sinon le match est rejeté)."""
    if tv is None:
        return []
    if not isinstance(tv, list):
        raise DonneeInvalide("tv : liste attendue")
    if len(tv) > MAX_CHAINES:
        raise DonneeInvalide("tv : trop de chaînes")
    propres = []
    for c in tv:
        if not isinstance(c, dict):
            raise DonneeInvalide("tv : chaîne mal formée")
        url = url_https(c.get("url"), "tv.url")
        if url and hotes_autorises is not None and hote(url) not in hotes_autorises:
            raise DonneeInvalide("tv.url : site non autorisé")
        propres.append({
            "chaine": texte(c.get("chaine"), "tv.chaine"),
            "acces": enum(c.get("acces", "inconnu"), ACCES_TV, "tv.acces"),
            "url": url,
            "confirme": c.get("confirme") is True,
            "partiel": c.get("partiel") is True,  # la chaîne ne montre qu'une partie de la compétition
        })
    return propres


def match(brut: dict, hotes_autorises: set[str] | None = None) -> dict:
    """Valide un match au format commun (voir providers/base.py) et renvoie une copie propre."""
    if not isinstance(brut, dict):
        raise DonneeInvalide("match : objet attendu")
    tv_propre = chaines(brut.get("tv"), hotes_autorises)
    propre = {
        "id": identifiant(brut.get("id")),
        "type": "match",
        "sport": enum(brut.get("sport"), SPORTS_EQUIPE, "sport"),
        "niveau": enum(brut.get("niveau"), NIVEAUX, "niveau"),
        "genre": enum(brut.get("genre"), GENRES_MATCH, "genre"),
        "competition": texte(brut.get("competition"), "competition"),
        "competition_id": identifiant(brut.get("competition_id"), "competition_id"),
        "debut": date_utc(brut.get("debut")),
        "domicile": texte(brut.get("domicile"), "domicile"),
        "exterieur": texte(brut.get("exterieur"), "exterieur"),
        "ville_domicile": texte(brut.get("ville_domicile"), "ville_domicile", obligatoire=False),
        "ville_exterieur": texte(brut.get("ville_exterieur"), "ville_exterieur", obligatoire=False),
        "lieu": texte(brut.get("lieu"), "lieu", obligatoire=False),
        "statut": enum(brut.get("statut"), STATUTS, "statut"),
        "score_domicile": score(brut.get("score_domicile"), "score_domicile"),
        "score_exterieur": score(brut.get("score_exterieur"), "score_exterieur"),
        "tv": tv_propre,
        "source": identifiant(brut.get("source"), "source"),
    }
    if propre["domicile"] == propre["exterieur"]:
        raise DonneeInvalide("une équipe ne peut pas jouer contre elle-même")
    return propre


def pays(valeur, champ: str = "pays", obligatoire: bool = False) -> str | None:
    """Code pays à 3 lettres majuscules (FRA, ITA…)."""
    if valeur in (None, ""):
        if obligatoire:
            raise DonneeInvalide(f"{champ} manquant")
        return None
    if not isinstance(valeur, str) or not _PAYS_OK.match(valeur):
        raise DonneeInvalide(f"{champ} : code pays invalide")
    return valeur


def rang(valeur, champ: str = "rang", minimum: int = 1) -> int:
    try:
        n = int(str(valeur).strip())
    except (TypeError, ValueError) as exc:
        raise DonneeInvalide(f"{champ} : rang non numérique") from exc
    if not minimum <= n <= MAX_RANG:
        raise DonneeInvalide(f"{champ} : rang hors limites")
    return n


def _liste(valeur, champ: str, maximum: int) -> list:
    if valeur is None:
        return []
    if not isinstance(valeur, list):
        raise DonneeInvalide(f"{champ} : liste attendue")
    if len(valeur) > maximum:
        raise DonneeInvalide(f"{champ} : trop d'éléments")
    for x in valeur:
        if not isinstance(x, dict):
            raise DonneeInvalide(f"{champ} : élément mal formé")
    return valeur


def _personne(brut: dict, champ: str, avec_rang: bool = True) -> dict:
    propre = {}
    if avec_rang:
        propre["rang"] = rang(brut.get("rang"), f"{champ}.rang")
    propre["nom"] = texte(brut.get("nom"), f"{champ}.nom")
    propre["nation"] = pays(brut.get("nation"), f"{champ}.nation")
    propre["ecart"] = texte(brut.get("ecart"), f"{champ}.ecart", obligatoire=False, max_len=20)
    return propre


def resultat(brut) -> dict | None:
    """Résultat allégé d'une épreuve : podium (3 max), classement (30 premiers), Français, leader (courses à étapes)."""
    if brut is None:
        return None
    if not isinstance(brut, dict):
        raise DonneeInvalide("resultat : objet attendu")
    podium = [_personne(p, "podium") for p in _liste(brut.get("podium"), "podium", 3)]
    classement = [_personne(p, "classement") for p in _liste(brut.get("classement"), "classement", MAX_CLASSEMENT)]
    francais = [_personne(p, "francais") for p in _liste(brut.get("francais"), "francais", MAX_FRANCAIS)]
    for p in francais:
        if p["nation"] not in (None, "FRA"):
            raise DonneeInvalide("francais : nation autre que FRA")
    leader = brut.get("leader")
    if leader is not None:
        if not isinstance(leader, dict):
            raise DonneeInvalide("leader : objet attendu")
        leader = _personne(leader, "leader", avec_rang=False)
    if not podium and not francais and leader is None:
        return None
    return {"podium": podium, "classement": classement, "francais": francais, "leader": leader}


def etapes(valeur) -> list[dict]:
    propres = []
    for e in _liste(valeur, "etapes", MAX_ETAPES):
        numero = e.get("numero")
        if not isinstance(numero, int) or isinstance(numero, bool) or not 0 <= numero <= 99:
            raise DonneeInvalide("etapes.numero invalide")
        propres.append({
            "numero": numero,
            "date": date_utc(e.get("date"), "etapes.date"),
            "nom": texte(e.get("nom"), "etapes.nom"),
            "depart": texte(e.get("depart"), "etapes.depart", obligatoire=False),
            "arrivee": texte(e.get("arrivee"), "etapes.arrivee", obligatoire=False),
            "parcours": texte(e.get("parcours"), "etapes.parcours", obligatoire=False, max_len=30),
        })
    return propres


def epreuve(brut: dict, hotes_autorises: set[str] | None = None) -> dict:
    """Valide une épreuve (sport individuel : course, Grand Prix, rallye…)."""
    if not isinstance(brut, dict):
        raise DonneeInvalide("epreuve : objet attendu")
    sport = enum(brut.get("sport"), SPORTS_INDIVIDUELS, "sport")
    registre = REGISTRE[sport]
    debut = date_utc(brut.get("debut"))
    fin = date_utc(brut.get("fin"), "fin") if brut.get("fin") else None
    if fin and fin < debut:
        raise DonneeInvalide("fin avant le début")
    code_pays = pays(brut.get("pays"))
    confirmee = brut.get("date_confirmee", True)
    if not isinstance(confirmee, bool):
        raise DonneeInvalide("date_confirmee : vrai ou faux attendu")
    return {
        "id": identifiant(brut.get("id")),
        "type": "epreuve",
        "sport": sport,
        "niveau": enum(brut.get("niveau", "pro"), NIVEAUX, "niveau"),
        "genre": enum(brut.get("genre"), GENRES, "genre"),
        "competition": texte(brut.get("competition"), "competition"),
        "competition_id": identifiant(brut.get("competition_id"), "competition_id"),
        "nom": texte(brut.get("nom"), "nom"),
        "discipline": enum(brut.get("discipline"), set(registre.get("disciplines", [])), "discipline"),
        "categorie": enum(brut.get("categorie"), set(registre.get("categories", [])), "categorie"),
        "debut": debut,
        "fin": fin,
        "date_confirmee": confirmee,
        "ville": texte(brut.get("ville"), "ville", obligatoire=False),
        "pays": code_pays,
        "en_france": code_pays == "FRA",
        "statut": enum(brut.get("statut"), STATUTS, "statut"),
        "etapes": etapes(brut.get("etapes")),
        "resultat": resultat(brut.get("resultat")),
        "tv": chaines(brut.get("tv"), hotes_autorises),
        "source": identifiant(brut.get("source"), "source"),
    }


def evenement(brut: dict, hotes_autorises: set[str] | None = None) -> dict:
    """Aiguille vers match() ou epreuve() selon le champ « type »."""
    if isinstance(brut, dict) and brut.get("type") == "epreuve":
        return epreuve(brut, hotes_autorises)
    return match(brut, hotes_autorises)


def classement(brut: dict) -> dict:
    """Classement d'une compétition (ex. championnat pilotes et constructeurs de F1)."""
    if not isinstance(brut, dict):
        raise DonneeInvalide("classement : objet attendu")
    tableaux = []
    for t in _liste(brut.get("tableaux"), "tableaux", MAX_TABLEAUX):
        lignes = []
        for l in _liste(t.get("lignes"), "lignes", 60):
            points = l.get("points")
            try:
                points = float(points)
            except (TypeError, ValueError) as exc:
                raise DonneeInvalide("points non numériques") from exc
            if not 0 <= points <= 5000:
                raise DonneeInvalide("points hors limites")
            lignes.append({
                "rang": rang(l.get("rang")),
                "nom": texte(l.get("nom"), "lignes.nom"),
                "nation": pays(l.get("nation"), "lignes.nation"),
                "equipe": texte(l.get("equipe"), "lignes.equipe", obligatoire=False),
                "points": int(points) if points.is_integer() else points,
                **({"joues": rang(l["joues"], "joues", minimum=0)} if l.get("joues") is not None else {}),
            })
        tableaux.append({"titre": texte(t.get("titre"), "tableaux.titre"), "lignes": lignes})
    return {
        "competition_id": identifiant(brut.get("competition_id"), "competition_id"),
        "saison": texte(brut.get("saison"), "saison", max_len=12),
        **({"collecte_le": date_utc(brut["collecte_le"], "collecte_le")} if brut.get("collecte_le") else {}),
        **({"en_retard": True} if brut.get("en_retard") is True else {}),
        "tableaux": tableaux,
    }


def slug(s: str) -> str:
    """« Max Verstappen » -> « max-verstappen » (pour fabriquer des identifiants)."""
    return re.sub(r"[^a-z0-9]+", "-", sans_accents(s)).strip("-")[:48] or "x"


def sans_accents(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


# --- Clubs locaux (collector/clubs.yaml) -------------------------------------
# Un lien de réseau social doit pointer vers le site de ce réseau ; « site » = site officiel du club (https).
HOTES_LIENS_CLUB = {
    "facebook": {"facebook.com", "www.facebook.com"},
    "instagram": {"instagram.com", "www.instagram.com"},
    "youtube": {"youtube.com", "www.youtube.com"},
    "helloasso": {"helloasso.com", "www.helloasso.com"},
    "scorenco": {"scorenco.com", "www.scorenco.com"},
    "site": None,
}
MAX_LIENS_CLUB = 6
MAX_EQUIPES_CLUB = 6


def club(brut: dict, villes_connues: set[str]) -> dict:
    """Valide un club de clubs.yaml : nom, sport connu, ville connue, liens https vers les bons sites."""
    if not isinstance(brut, dict):
        raise DonneeInvalide("club : objet attendu")
    nom = texte(brut.get("nom"), "club.nom")
    sport = enum(brut.get("sport"), set(REGISTRE), "club.sport")
    ville = texte(brut.get("ville"), "club.ville")
    if ville not in villes_connues:
        raise DonneeInvalide(f"club.ville : ville inconnue ({ville})")
    equipes = brut.get("equipes") or [nom]
    if not isinstance(equipes, list) or len(equipes) > MAX_EQUIPES_CLUB:
        raise DonneeInvalide("club.equipes : liste trop longue ou mal formée")
    equipes = [texte(e, "club.equipes") for e in equipes]
    liens = []
    for l in _liste(brut.get("liens") or [], "club.liens", MAX_LIENS_CLUB):
        if not isinstance(l, dict):
            raise DonneeInvalide("club.liens : objet attendu")
        type_ = enum(l.get("type"), set(HOTES_LIENS_CLUB), "club.liens.type")
        url = url_https(l.get("url"), "club.liens.url")
        if not url:
            raise DonneeInvalide("club.liens.url manquant")
        hotes = HOTES_LIENS_CLUB[type_]
        if hotes is not None and hote(url) not in hotes:
            raise DonneeInvalide(f"club.liens.url : {type_} doit pointer vers {sorted(hotes)[0]}")
        liens.append({"type": type_, "url": url})
    return {"id": f"{sport}:{slug(nom)}", "nom": nom, "sport": sport, "ville": ville, "equipes": equipes,
            "liens": liens}


# --- Athlètes (listes officielles : FIS, UCI, IBU, World Aquatics) ------------------------------------------------
# Liste FERMÉE des champs publiés : nom, nation, genre, catégorie, niveau, disciplines. Tout le reste (date ou année
# de naissance, club, photo, numéro de licence, identifiant de la source…) est jeté ici, quelle que soit la source.
CATEGORIES_ATHLETE = {"senior", "junior"}
NIVEAUX_ATHLETE = {"international", "national"}
GENRES_ATHLETE = {"hommes", "femmes"}
MAX_DISCIPLINES_ATHLETE = 8


def athlete(brut: dict) -> dict:
    """Valide un athlète venu d'une liste officielle et ne garde que les champs autorisés."""
    if not isinstance(brut, dict):
        raise DonneeInvalide("athlete : objet attendu")
    sport = enum(brut.get("sport"), SPORTS_INDIVIDUELS, "athlete.sport")
    nom = texte(brut.get("nom"), "athlete.nom")
    if len(nom) < 3 or not any(c.isalpha() for c in nom):
        raise DonneeInvalide("athlete.nom : trop court")
    disciplines = brut.get("disciplines") or []
    if not isinstance(disciplines, list) or len(disciplines) > MAX_DISCIPLINES_ATHLETE:
        raise DonneeInvalide("athlete.disciplines : liste attendue")
    autorisees = set(REGISTRE[sport].get("disciplines") or [])
    disciplines = sorted({enum(d, autorisees, "athlete.disciplines") for d in disciplines})
    return {
        "id": f"{sport}:{slug(nom)}",
        "nom": nom,
        "sport": sport,
        "nation": pays(brut.get("nation"), "athlete.nation", obligatoire=True),
        "genre": enum(brut.get("genre"), GENRES_ATHLETE, "athlete.genre"),
        "categorie": enum(brut.get("categorie"), CATEGORIES_ATHLETE, "athlete.categorie"),
        "niveau": enum(brut.get("niveau"), NIVEAUX_ATHLETE, "athlete.niveau"),
        "disciplines": disciplines,
    }

