"""Interface commune à toutes les sources de données.

Chaque fournisseur renvoie des dictionnaires « Evenement » ; build.py les valide ensuite avec
validate.evenement(). Ajouter une source = écrire une classe qui hérite de Fournisseur et
implémente evenements() (et, si la source en publie, classements()).

Evenement de type "match" (sports d'équipe) :
    id, type="match", sport, niveau ("pro" | "amateur"), genre ("hommes" | "femmes"),
    competition, competition_id, debut (ISO 8601), domicile, exterieur,
    ville_domicile, ville_exterieur, lieu, statut, score_domicile, score_exterieur,
    tv (liste de {"chaine", "acces", "url", "confirme"}), source

Evenement de type "epreuve" (sports individuels) :
    id, type="epreuve", sport, genre ("hommes" | "femmes" | "mixte"), competition,
    competition_id, nom, discipline, categorie (valeurs fermées : collector/sports.yaml),
    debut, fin, date_confirmee, ville, pays (code à 3 lettres), statut,
    etapes (liste de {"numero", "date", "nom", "depart", "arrivee", "parcours"}),
    resultat ({"podium": [...3], "francais": [...], "leader": {...}} ou None), tv, source

statut : "a_venir" | "en_cours" | "termine" | "reporte" | "annule"
"""
from __future__ import annotations

import logging
import os
import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from typing import Any

import requests

log = logging.getLogger("collecteur")

# User-Agent générique : aucune donnée personnelle (règle de sécurité du projet).
USER_AGENT = "JayClemSports-collecteur/1.0 (+https://github.com)"
DELAI_ENTRE_REQUETES = 1.5  # secondes, pour ne pas surcharger les sites
ATTENTE_MAX_429 = 120       # secondes : pause maximale quand un site répond « trop de requêtes » (TheSportsDB demande 120 s : respecté)
NOUVEAUX_ESSAIS_429 = 3     # après un refus 429, jusqu'à 3 nouveaux essais, avec des pauses de plus en plus longues
TAILLE_MAX_PAGE = 3_000_000  # octets : une page web plus grosse est refusée
BUDGET_ATTENTE_429 = 900    # secondes d'attente 429 au plus par source et par collecte (le robot ne traîne pas des heures)


class SourceIndisponible(RuntimeError):
    """La source n'a pas répondu correctement ; le build continue sans elle."""


class Fournisseur:
    nom = "base"
    delai = DELAI_ENTRE_REQUETES  # une source peut demander plus lent (limite de sa clé gratuite)

    def __init__(self, session: requests.Session | None = None, hors_ligne: bool = False):
        self.session = session or requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self.hors_ligne = hors_ligne
        self._derniere_requete = 0.0
        self._attente_429 = 0.0  # temps déjà passé à attendre après des refus 429
        self.maintenant = datetime.now(timezone.utc)  # remplacé par build.py (date de référence)

    @staticmethod
    def cle(nom_variable: str) -> str | None:
        """Lit une clé d'API dans les variables d'environnement (jamais dans le code)."""
        valeur = os.environ.get(nom_variable, "").strip()
        return valeur or None

    def _requete_http(self, url: str, params: dict | None = None, headers: dict | None = None,
                      *, donnees: dict | None = None, flux: bool = False) -> requests.Response:
        """Requête commune (nom réservé : les sources ont souvent leur propre _get).
        GET par défaut ; POST de formulaire si `donnees` est donné (ex. classements UCI) ; `flux` : corps lu plus tard, par morceaux."""
        attente = self.delai - (time.monotonic() - self._derniere_requete)
        if attente > 0:
            time.sleep(attente)

        def envoyer():
            if donnees is not None:
                return self.session.post(url, params=params, data=donnees, headers=headers, timeout=20)
            return self.session.get(url, params=params, headers=headers, timeout=20, stream=flux)

        try:
            r = envoyer()
            self._derniere_requete = time.monotonic()
            essai = 0
            # trop de requêtes : pauses de plus en plus longues (20, 40, 60 s), puis la source est déclarée en panne
            while r.status_code == 429 and essai < NOUVEAUX_ESSAIS_429 and self._attente_429 < BUDGET_ATTENTE_429:
                essai += 1
                pause = self._pause_429(r.headers.get("Retry-After"), essai)
                self._attente_429 += pause
                time.sleep(pause)
                r = envoyer()
                self._derniere_requete = time.monotonic()
            r.raise_for_status()
            return r
        except requests.RequestException as exc:
            raise self._erreur_source_http(url, exc) from None

    def _erreur_source_http(self, url: str, exc: Exception) -> "SourceIndisponible":
        # On ne journalise que l'hôte : l'URL complète pourrait contenir une clé.
        # Le code HTTP (404, 429…) aide au diagnostic et ne contient aucune donnée sensible.
        hote = requests.utils.urlparse(url).hostname
        code = getattr(getattr(exc, "response", None), "status_code", None)
        detail = f"{type(exc).__name__} {code}" if code else type(exc).__name__
        return SourceIndisponible(f"{self.nom} : échec de la requête vers {hote} ({detail})")

    def get_json(self, url: str, params: dict | None = None, headers: dict | None = None) -> Any:
        r = self._requete_http(url, params, headers)
        try:
            return r.json()
        except ValueError as exc:
            raise self._erreur_source_http(url, exc) from None

    def post_json(self, url: str, donnees: dict, headers: dict | None = None) -> Any:
        """POST de formulaire, réponse JSON (lecture seule : ces adresses renvoient des listes publiques)."""
        r = self._requete_http(url, headers=headers, donnees=donnees)
        try:
            return r.json()
        except ValueError as exc:
            raise self._erreur_source_http(url, exc) from None

    def get_octets(self, url: str, max_octets: int) -> bytes:
        """Fichier brut (ex. zip) lu par morceaux : au-delà de max_octets, il est refusé sans être lu en entier."""
        r = self._requete_http(url, flux=True)
        morceaux, total = [], 0
        try:
            for morceau in r.iter_content(65536):
                total += len(morceau)
                if total > max_octets:
                    raise SourceIndisponible(f"{self.nom} : fichier trop gros (plus de {max_octets} octets)")
                morceaux.append(morceau)
        except requests.RequestException as exc:
            raise self._erreur_source_http(url, exc) from None
        finally:
            r.close()
        return b"".join(morceaux)

    def get_texte(self, url: str, max_octets: int = TAILLE_MAX_PAGE) -> tuple[str, str]:
        """Page web brute (jamais exécutée ni affichée) et son adresse finale après redirection.
        Une page plus grosse que max_octets est refusée."""
        r = self._requete_http(url)
        if len(r.content) > max_octets:
            raise SourceIndisponible(f"{self.nom} : page trop grosse ({len(r.content)} octets)")
        return r.text, r.url

    @staticmethod
    def _pause_429(retry_after, essai: int = 1) -> float:
        """Pause avant le n-ième nouvel essai : 20 s × n, ou plus si le site le demande (Retry-After), bornée à ATTENTE_MAX_429."""
        pause = 20.0 * essai
        try:
            pause = max(pause, float(retry_after))
        except (TypeError, ValueError):
            pass
        return min(pause, ATTENTE_MAX_429)

    def evenements(self, competition: dict, jours_a_venir: int | None, jours_resultats: int) -> list[dict]:
        """Matchs ou épreuves de la compétition ; [] si la source ne la couvre pas."""
        raise NotImplementedError

    def classements(self, competition: dict) -> dict | None:
        """Classement de la compétition, si la source en publie un (sinon None)."""
        return None


TAILLE_CLASSEMENT = 30  # lignes du classement gardées (en plus des Français, tous gardés jusqu'à 30)


def podium_et_francais(lignes: list[dict]) -> dict | None:
    """Réduit un classement complet au format de l'appli : les 3 premiers, les 30 premiers et les Français.

    lignes : [{"rang", "nom", "nation", "ecart"}, ...] (rang entier, nation code à 3 lettres)."""
    propres = [l for l in lignes if isinstance(l.get("rang"), int) and l.get("nom")]
    propres.sort(key=lambda l: l["rang"])
    if not propres:
        return None
    francais = [{"rang": l["rang"], "nom": l["nom"], "nation": "FRA", "ecart": l.get("ecart")}
                for l in propres if l.get("nation") == "FRA"][:30]
    classement = [{"rang": l["rang"], "nom": l["nom"], "nation": l.get("nation"), "ecart": l.get("ecart")}
                  for l in propres[:TAILLE_CLASSEMENT]]
    return {"podium": propres[:3], "classement": classement, "francais": francais, "leader": None}


def tableau_general(titre: str, lignes: list[dict], source: str) -> dict | None:
    """Classement général d'une Coupe du monde : les 30 premiers et tous les Français (30 de plus au maximum), avec leur vraie place.

    lignes : [{"rang", "nom", "nation", "points"}, ...]. None si personne n'est classé. Une ligne illisible : pas de classement
    plutôt qu'un classement à trous (le dernier publié est alors repris)."""
    for l in lignes:
        if not isinstance(l.get("rang"), int) or not l.get("nom") or not l.get("nation") or not isinstance(l.get("points"), (int, float)):
            raise SourceIndisponible(f"{source} : classement illisible ({titre})")
    ordre = sorted(lignes, key=lambda l: l["rang"])
    francais = [l for l in ordre[TAILLE_CLASSEMENT:] if l["nation"] == "FRA"][:30]
    gardees = [{"rang": l["rang"], "nom": l["nom"], "nation": l["nation"], "equipe": None, "points": l["points"]}
               for l in ordre[:TAILLE_CLASSEMENT] + francais]
    return {"titre": titre, "lignes": gardees} if gardees else None


def statut_par_dates(debut: datetime | None, fin: datetime | None, maintenant: datetime) -> str:
    """Statut d'une épreuve d'après ses dates (une épreuve sans heure de fin dure la journée)."""
    if debut is None:
        return "a_venir"
    fin = fin or debut.replace(hour=23, minute=59)
    if maintenant < debut:
        return "a_venir"
    if maintenant <= fin:
        return "en_cours"
    return "termine"


def lire_date(valeur) -> datetime | None:
    if not isinstance(valeur, str) or not valeur:
        return None
    try:
        d = datetime.fromisoformat(valeur.replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def heure_utc(jour: str, heures: int, minutes: int, fuseau: ZoneInfo) -> str:
    """("2026-12-26", 13, 40, Paris) -> "2026-12-26T12:40:00Z"."""
    local = datetime.strptime(jour, "%Y-%m-%d").replace(hour=heures, minute=minutes, tzinfo=fuseau)
    return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ecart_court(valeur) -> str | None:
    """Temps ou écart affichable (« +1:23.4 ») ; trop long ou bizarre -> None."""
    if valeur in (None, ""):
        return None
    s = str(valeur).strip()
    return s if len(s) <= 20 and "<" not in s and ">" not in s else None


TAILLE_MAX_PRECEDENT = 5_000_000


def resultats_precedents(dossier, fichiers, prefixe: str) -> dict[str, dict]:
    """Résultats publiés la fois précédente (dossier `precedent/sports/<fichier>.json`), par identifiant d'épreuve.

    Sert à ne pas relire chaque collecte les courses finies. Ce sont des données externes : build.py les revalide."""
    from pathlib import Path
    import json
    sortie: dict[str, dict] = {}
    if not dossier:
        return sortie
    for nom in fichiers:
        f = Path(dossier) / "sports" / f"{nom}.json"
        if not f.is_file() or f.stat().st_size > TAILLE_MAX_PRECEDENT:
            continue
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        for e in (data.get("evenements") or []) if isinstance(data, dict) else []:
            if isinstance(e, dict) and str(e.get("id", "")).startswith(prefixe) and isinstance(e.get("resultat"), dict):
                sortie[e["id"]] = e["resultat"]
    return sortie
