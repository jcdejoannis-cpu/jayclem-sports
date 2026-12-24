"""Hockey sur glace : site officiel de la Fédération française de hockey sur glace (FFHG).

Les pages « Calendrier / Résultats » de www.hockeyfrance.com chargent leurs matchs depuis l'adresse publique
`/competitions/wp-admin/admin-ajax.php` (JSON, sans clé). robots.txt du site : tout est autorisé, sauf les
statistiques individuelles (que l'on ne lit pas).

Chemin :
    get_competition_by_type?id_type=<type>   -> une compétition par saison (« saison » 2027 = 2026-2027)
    get_phases?competition_id=<id>           -> phases (saison régulière, séries…)
    get_rencontres?competition_id&phase_id   -> tous les matchs d'une phase (équipes, date à l'heure de Paris, score)
    get_classementsphase?phase_id=<id>       -> classement de la phase (points)

Bloc `ffhg:` d'une compétition dans config.yaml : {type: <numéro de type FFHG>}.
Seuls les noms d'équipes, les dates, les scores et les points sont gardés : pas de logo, de joueur ni de pénalité.
"""
from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from .base import Fournisseur, SourceIndisponible
from .ffhb import joli_nom

log = logging.getLogger("collecteur")

API = "https://www.hockeyfrance.com/competitions/wp-admin/admin-ajax.php"
PARIS = ZoneInfo("Europe/Paris")
MAX_PHASES = 12
PAR_PAGE = 1000
MAX_EQUIPES_CLASSEMENT = 60
MAX_TABLEAUX = 6             # tableaux gardés par compétition

# Noms déjà utilisés dans l'appli (TheSportsDB) : les suivis existants gardent le même identifiant.
NOMS = {
    "Anglet Hormadi": "Hormadi Anglet",
    "Pionniers de Chamonix": "Pionniers de Chamonix Mont-Blanc",
    "Tou": "Tours",  # abrégé dans les matchs, en entier dans le classement
}
_DATE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")


def heure_paris(texte) -> str | None:
    """« 2026-09-15 20:00 » (heure de Paris) -> « 2026-09-15T18:00:00Z »."""
    if not isinstance(texte, str) or not _DATE.match(texte.strip()):
        return None
    d = datetime.strptime(texte.strip(), "%Y-%m-%d %H:%M").replace(tzinfo=PARIS)
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _entier(valeur) -> int | None:
    if isinstance(valeur, bool):
        return None
    if isinstance(valeur, int):
        return valeur
    if isinstance(valeur, str) and valeur.strip().isdigit():
        return int(valeur.strip())
    return None


class FFHG(Fournisseur):
    nom = "ffhg"
    complet = True  # saison entière : TheSportsDB n'est plus sollicité pour ces compétitions
    delai = 1.0

    def __init__(self, *args, fixtures: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}
        self._noms: dict[int, str] = {}        # identifiant FFHG d'une équipe -> nom affiché
        self._phases: dict[str, list[tuple[int, str, str]]] = {}  # compétition -> (phase, titre, saison) lues

    # --- Lecture ------------------------------------------------------------
    def _get(self, action: str, **params) -> list | dict:
        cle = f"ffhg:{action}-" + "-".join(str(v) for v in params.values())
        if self.hors_ligne:
            data = self.fixtures.get(cle)
            if data is None:
                raise SourceIndisponible(f"{self.nom} : réponse absente des fausses données ({cle})")
        else:
            data = self.get_json(API, params={"action": action, **params})
        if not isinstance(data, dict) or data.get("success") is not True:
            raise SourceIndisponible(f"{self.nom} : réponse inattendue ({action})")
        contenu = (data.get("data") or {})
        return contenu.get("data") if isinstance(contenu, dict) else None

    def _saisons(self, type_ffhg: int) -> list[dict]:
        """Compétitions FFHG à lire : la saison la plus récente, et la précédente jusqu'à fin octobre
        (ses séries d'avril restent dans les 6 mois de résultats)."""
        liste = self._get("get_competition_by_type", id_type=type_ffhg)
        saisons = sorted((c for c in liste or [] if isinstance(c, dict) and _entier(c.get("id"))
                          and _entier(c.get("saison"))), key=lambda c: _entier(c["saison"]))
        if not saisons:
            raise SourceIndisponible(f"{self.nom} : aucune saison pour le type {type_ffhg}")
        retenues = [saisons[-1]]
        derniere = _entier(saisons[-1]["saison"])
        if len(saisons) > 1 and self.maintenant < datetime(derniere - 1, 11, 1, tzinfo=timezone.utc):
            retenues.insert(0, saisons[-2])
        return retenues

    # --- Matchs ---------------------------------------------------------------
    def evenements(self, competition: dict, jours_a_venir, jours_resultats: int) -> list[dict]:
        regle = competition.get("ffhg")
        if not isinstance(regle, dict) or not _entier(regle.get("type")):
            return []
        evenements: list[dict] = []
        phases_lues: list[tuple[int, str, str]] = []
        for saison in self._saisons(_entier(regle["type"])):
            comp_id = _entier(saison["id"])
            phases = [p for p in self._get("get_phases", competition_id=comp_id) or []
                      if isinstance(p, dict) and _entier(p.get("id")) and p.get("visible") is not False]
            for phase in phases[:MAX_PHASES]:
                phase_id = _entier(phase["id"])
                rencontres = self._get("get_rencontres", competition_id=comp_id, phase_id=phase_id, par_page=PAR_PAGE)
                for r in rencontres or []:
                    match = self._match(r, competition) if isinstance(r, dict) else None
                    if match:
                        evenements.append(match)
                annee = _entier(saison["saison"])
                titre = re.sub(r"\s+", " ", str(phase.get("libelle") or "Classement")).strip()[:60] or "Classement"
                phases_lues.append((phase_id, titre, f"{annee - 1}-{annee}"))
        self._phases[competition["id"]] = phases_lues
        return evenements

    def _nom(self, equipe) -> str | None:
        if not isinstance(equipe, dict) or not _entier(equipe.get("id")):
            return None  # « Non assigné » (tour pas encore tiré) ou donnée bizarre
        ident = _entier(equipe["id"])
        complet = re.sub(r"\s+", " ", str(equipe.get("libelle_complet") or "")).strip()
        court = re.sub(r"\s+", " ", str(equipe.get("libelle_court") or "")).strip()
        if complet and not complet.isupper():
            nom = NOMS.get(complet, complet)
            self._noms[ident] = nom  # le nom soigné sert aussi quand une autre page l'écrit en majuscules
            return nom
        if ident in self._noms:
            return self._noms[ident]
        brut = complet or court
        nom = joli_nom(brut) if brut else None
        return NOMS.get(nom, nom)

    def _match(self, r: dict, competition: dict) -> dict | None:
        ident = _entier(r.get("id"))
        dom_eq, ext_eq = r.get("receveur"), r.get("visiteur")
        dom, ext = self._nom(dom_eq), self._nom(ext_eq)
        debut = heure_paris(r.get("date_rencontre"))
        if not ident or not dom or not ext or not debut:
            return None
        scores = {}
        for s in r.get("score") or []:
            if isinstance(s, dict) and _entier(s.get("equipe_id")) is not None:
                scores[_entier(s["equipe_id"])] = _entier(s.get("score"))
        s_dom, s_ext = scores.get(_entier(dom_eq["id"])), scores.get(_entier(ext_eq["id"]))
        etat = r.get("etat")
        if etat == "T":
            statut = "termine"
        elif etat == "E":
            statut = "en_cours"
        elif etat == "R":
            statut = "reporte"
        else:
            d = datetime.fromisoformat(debut.replace("Z", "+00:00"))
            statut = "reporte" if self.maintenant - d > timedelta(days=2) else "a_venir"
        joue = statut in ("termine", "en_cours") and s_dom is not None and s_ext is not None
        if statut == "termine" and not joue:
            return None  # terminé sans score lisible : on n'invente rien
        lieu = (r.get("lieu_de_pratique") or {}).get("nom") if isinstance(r.get("lieu_de_pratique"), dict) else None
        return {
            "id": f"ffhg:{ident}",
            "type": "match",
            "sport": "hockey",
            "niveau": competition.get("niveau", "pro"),
            "genre": competition.get("genre", "hommes"),
            "competition": competition["nom"],
            "competition_id": competition["id"],
            "debut": debut,
            "domicile": dom,
            "exterieur": ext,
            "ville_domicile": None,
            "ville_exterieur": None,
            "lieu": lieu if isinstance(lieu, str) and lieu.strip() else None,
            "statut": statut,
            "score_domicile": s_dom if joue else None,
            "score_exterieur": s_ext if joue else None,
            "tv": [],
            "source": self.nom,
        }

    # --- Classement -------------------------------------------------------------
    def classements(self, competition: dict) -> dict | None:
        """Classement de chaque phase de la dernière saison qui en publie un (ex. poules A et B). Une phase plus récente
        entre les mêmes équipes (ex. poule de maintien) passe avant la précédente."""
        phases = self._phases.get(competition["id"]) or []
        tableaux: list[dict] = []
        saison = phases[-1][2] if phases else None
        echecs = 0
        for phase_id, titre, annee in reversed(phases):
            if annee != saison and tableaux:
                break
            try:
                nouveaux = self._tableaux_phase(phase_id, titre)
            except SourceIndisponible:
                echecs += 1
                continue
            if not nouveaux:
                continue
            saison = annee
            deja = {l["nom"] for t in tableaux for l in t["lignes"]}
            place = len(tableaux) if deja & {l["nom"] for t in nouveaux for l in t["lignes"]} else 0
            tableaux[place:place] = nouveaux
        if echecs and not tableaux:
            raise SourceIndisponible(f"{self.nom} : classement de {competition['id']} indisponible")
        return {"competition_id": competition["id"], "saison": saison, "tableaux": tableaux[:MAX_TABLEAUX]} if tableaux else None

    def _tableaux_phase(self, phase_id: int, titre: str) -> list[dict]:
        """Un tableau par poule : la fédération renvoie un classement seul, ou une liste quand la phase a plusieurs poules."""
        data = self._get("get_classementsphase", phase_id=phase_id)
        poules = [self._lignes(p.get("positions")) for p in (data if isinstance(data, list) else [data]) if isinstance(p, dict)]
        poules = [lignes for lignes in poules if lignes]
        return [{"titre": titre if len(poules) == 1 else f"{titre[:50]}, poule {n}", "lignes": lignes} for n, lignes in enumerate(poules, 1)]

    def _lignes(self, positions) -> list[dict]:
        lignes = []
        for p in positions[:MAX_EQUIPES_CLASSEMENT] if isinstance(positions, list) else []:
            if not isinstance(p, dict):
                return []
            equipe = p.get("equipe") if isinstance(p.get("equipe"), dict) else {}
            nom = self._noms.get(_entier(equipe.get("id"))) or (
                joli_nom(str(equipe.get("nom_court"))) if equipe.get("nom_court") else None)
            v = sum(_entier(p.get(k)) or 0 for k in ("nombre_victoire", "nombre_vprl"))
            d = sum(_entier(p.get(k)) or 0 for k in ("nombre_defaite", "nombre_dprl"))
            if not nom or not _entier(p.get("position")) or _entier(p.get("nombre_point")) is None:
                return []  # une ligne illisible : pas de classement plutôt qu'un classement à trous
            lignes.append({"rang": _entier(p["position"]), "nom": nom, "nation": None, "joues": v + d,
                           "equipe": f"{v} V · {d} D", "points": _entier(p["nombre_point"])})
        return lignes if any(l["joues"] for l in lignes) else []
