"""Handball international : site officiel de la Fédération internationale (IHF, www.ihf.info).

Ce n'est pas une API : chaque compétition a une page par jour de matchs
(`<adresse de la compétition>/matches/AAAA-MM-JJ`). On n'y lit que les blocs de match
(`data-ihf-competitions-match-id`) : phase, salle, les deux équipes, le score et l'heure. robots.txt : /competitions autorisé.

Bloc `ihf:` d'une compétition dans config.yaml :
    recherche : men ou women. L'édition est trouvée toute seule dans la page /competitions (« 30th-ihf-mens-handball-world-
              championship-2027-germany ») : rien à changer quand un nouveau Mondial est annoncé.
    fuseau  : fuseau horaire des pays hôtes (heure d'Europe centrale jusqu'en 2031, sauf des matchs en Islande en 2031). L'heure publiée est l'heure locale, marquée à tort « Z » (UTC) :
              « Local time 14:30 - GMT 13:30 » pour <time datetime="…T14:30:00Z">.

Les matchs dont les équipes ne sont pas encore connues (« W QF2 », « A3 ») sont ignorés : ils apparaîtront
quand l'IHF publiera les noms. Les noms de pays sont mis en français.
"""
from __future__ import annotations

import html
import logging
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from . import pays
from .base import Fournisseur, SourceIndisponible

log = logging.getLogger("collecteur")

SITE = "https://www.ihf.info"
MAX_JOURS = 30
TAILLE_MAX = 3_000_000
# seulement le Mondial seniors en salle : ni beach, ni juniors, ni clubs, ni fauteuil
_EDITION = re.compile(r'href="(/competitions/(men|women)/\d+/\d+(?:st|nd|rd|th)-ihf-(?:wo)?men(?:039)?s-(?:handball-)?world-championship-(20\d\d)(?:-[a-z0-9-]*)?/\d+)"')
_JOUR = re.compile(r'href="(/competitions/[a-z0-9-]+/\d+/[a-z0-9-]+/\d+/matches/(\d{4}-\d{2}-\d{2}))"')
_BLOC = re.compile(r'data-ihf-competitions-match-id="(\d{1,9})"\s+data-ihf-competitions-match-status="([A-Z]{0,3})"'
                   r'(.*?)(?=data-ihf-competitions-match-id=|$)', re.S)
_PHASE = re.compile(r'class="groupName[^"]*">(.*?)</div>', re.S)
_SALLE = re.compile(r'class="arena[^"]*">(.*?)</p>', re.S)
_PAYS = re.compile(r'class="country[^"]*">(.*?)</div>', re.S)
_EQUIPE = re.compile(r'<a [^>]*href="[^"]*/team-matches/\d+"[^>]*>(.*?)</a>', re.S)
_SCORE = re.compile(r'id="ihf-competitions-score-\d+"[^>]*>\s*(\d{1,3})\s*-\s*(\d{1,3})\s*</div>')
_HEURE = re.compile(r'<time datetime="(\d{4}-\d{2}-\d{2})T(\d{2}):(\d{2}):\d{2}Z?"')

PHASES = {
    "preliminary round": "Tour préliminaire", "main round": "Tour principal", "president's cup": "Coupe du Président",
    "quarter-finals": "Quart de finale", "semi-finals": "Demi-finale", "final": "Finale",
    "bronze medal match": "Match pour la 3e place", "bronze medal": "Match pour la 3e place", "gold medal": "Finale",
}


def texte_net(fragment: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))).strip()


def phase_fr(texte: str) -> str | None:
    """« Preliminary round Group D » -> « Tour préliminaire, groupe D »."""
    t = texte.lower()
    for anglais, francais in PHASES.items():
        if t.startswith(anglais):
            reste = texte[len(anglais):].strip()
            groupe = re.match(r"^group ([A-Z0-9]{1,2})$", reste, re.I)
            return f"{francais}, groupe {groupe.group(1).upper()}" if groupe else francais
    return None


class IHF(Fournisseur):
    nom = "ihf"
    complet = True  # tout le tournoi : TheSportsDB n'est plus sollicité
    delai = 1.0

    def __init__(self, *args, fixtures: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}

    def _page(self, chemin: str) -> str:
        if self.hors_ligne:
            page = self.fixtures.get(f"ihf:{chemin}")
            if not isinstance(page, str):
                raise SourceIndisponible(f"{self.nom} : page absente des fausses données ({chemin})")
            return page
        return self.get_texte(SITE + chemin, TAILLE_MAX)[0]

    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        regle = competition.get("ihf")
        if not isinstance(regle, dict):
            return []
        try:
            fuseau = ZoneInfo(str(regle.get("fuseau") or "UTC"))
        except (ZoneInfoNotFoundError, ValueError):
            raise SourceIndisponible(f"{self.nom} : fuseau inconnu ({competition['id']})") from None
        evenements: list[dict] = []
        for adresse in self._editions(str(regle.get("recherche")), competition["id"]):
            evenements += self._edition(adresse, competition, fuseau)
        return evenements

    def _editions(self, recherche: str, comp_id: str) -> list[str]:
        """Le Mondial de cette année et de la suivante (celui de l'an dernier jusqu'à juillet : ses résultats sont encore affichés)."""
        trouvees = {chemin: int(annee) for chemin, genre, annee in _EDITION.findall(self._page("/competitions")) if genre == recherche}
        if not trouvees:
            raise SourceIndisponible(f"{self.nom} : aucun Mondial dans la liste ({comp_id})")
        annee = self.maintenant.year
        utiles = {annee, annee + 1} | ({annee - 1} if self.maintenant.month <= 7 else set())
        return sorted((c for c, a in trouvees.items() if a in utiles), key=trouvees.get)

    def _edition(self, adresse: str, competition: dict, fuseau: ZoneInfo) -> list[dict]:
        numero = adresse.rsplit("/", 1)[1]

        def jours_de(page: str) -> list[tuple[str, str]]:
            # l'IHF écrit parfois le nom autrement dans ses liens (« men039s ») : on garde les liens de ce numéro
            return sorted({(jour, chemin) for chemin, jour in _JOUR.findall(page)
                           if chemin.split("/matches/")[0].endswith("/" + numero)})

        # la page d'accueil ne donne que le premier jour ; la page d'un jour donne la liste de tous les jours
        premiers = jours_de(self._page(adresse))
        if not premiers:
            log.info("%s/%s : programme des matchs pas encore publié", self.nom, competition["id"])
            return []
        pages = {premiers[0][1]: self._page(premiers[0][1])}
        jours = sorted(set(premiers) | set(jours_de(pages[premiers[0][1]])))
        evenements: list[dict] = []
        for _jour, chemin in jours[:MAX_JOURS]:
            page = pages.get(chemin) or self._page(chemin)
            for ident, statut, bloc in _BLOC.findall(page):
                match = self._match(ident, statut, bloc, competition, fuseau)
                if match:
                    evenements.append(match)
        return evenements

    def _match(self, ident: str, statut_ihf: str, bloc: str, competition: dict, fuseau: ZoneInfo) -> dict | None:
        # une équipe connue a un lien vers ses matchs ; « W QF2 » ou « A3 » n'en a pas
        equipes = [texte_net(m.group(1)) if (m := _EQUIPE.search(c)) else "" for c in _PAYS.findall(bloc)]
        heure = _HEURE.search(bloc)
        if len(equipes) != 2 or not all(equipes) or not heure:
            return None  # équipes pas encore connues
        jour, hh, mm = heure.groups()
        if (hh, mm) == ("00", "00"):
            return None  # heure pas encore fixée
        try:
            local = datetime.strptime(f"{jour} {hh}:{mm}", "%Y-%m-%d %H:%M").replace(tzinfo=fuseau)
        except ValueError:
            return None
        debut = local.astimezone(timezone.utc)
        score = _SCORE.search(bloc)
        if statut_ihf == "E" and score:
            statut = "termine"
        elif score and debut <= self.maintenant:
            statut = "en_cours"  # score affiché mais match pas encore déclaré fini
        else:
            score = None
            statut = "reporte" if self.maintenant - debut > timedelta(days=2) else "a_venir"
        trouve_phase, trouve_salle = _PHASE.search(bloc), _SALLE.search(bloc)
        phase = phase_fr(texte_net(trouve_phase.group(1))) if trouve_phase else None
        salle = texte_net(trouve_salle.group(1)) if trouve_salle else ""
        return {
            "id": f"ihf:{ident}",
            "type": "match",
            "sport": competition.get("sport", "hand"),
            "niveau": competition.get("niveau", "pro"),
            "genre": competition.get("genre", "hommes"),
            "competition": competition["nom"] + (f" – {phase}" if phase else ""),
            "competition_id": competition["id"],
            "debut": debut.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "domicile": pays.nom_selection(equipes[0]),
            "exterieur": pays.nom_selection(equipes[1]),
            "ville_domicile": None,
            "ville_exterieur": None,
            "lieu": salle[:80] or None,
            "statut": statut,
            "score_domicile": int(score.group(1)) if score else None,
            "score_exterieur": int(score.group(2)) if score else None,
            "tv": [],
            "source": self.nom,
        }
