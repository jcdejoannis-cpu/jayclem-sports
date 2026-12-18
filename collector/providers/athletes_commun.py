"""Socle commun des lecteurs d'athlètes (listes officielles : FIS, UCI, IBU, World Aquatics).

Un lecteur d'athlètes renvoie des dictionnaires « bruts » :
    {"sport", "nom", "nation", "genre" (hommes | femmes), "categorie" (senior | junior),
     "niveau" (international | national), "disciplines": [...]}
Ils sont ensuite validés par validate.athlete(), qui ne garde QUE ces champs.

Vie privée : les sources donnent aussi la date de naissance, le club, des numéros de licence. Un lecteur peut lire
l'année de naissance pour classer junior / senior et écarter les plus jeunes (`age_min` dans config.yaml), mais ne la
renvoie jamais.
"""
from __future__ import annotations

import re

from .base import Fournisseur, SourceIndisponible


def nom_propre(nom_famille, prenom) -> str | None:
    """« POGAČAR » + « Tadej » -> « Tadej Pogačar » (les sources écrivent le nom de famille en capitales)."""
    def casse(s: str) -> str:
        return re.sub(r"[^\W\d_]+", lambda m: m.group(0)[:1].upper() + m.group(0)[1:].lower(), s)
    nf = " ".join(str(nom_famille or "").split())
    pr = " ".join(str(prenom or "").split())
    if not nf:
        return None
    nf = casse(nf) if nf.isupper() or nf.islower() else nf
    pr = casse(pr) if pr.isupper() or pr.islower() else pr
    return f"{pr} {nf}".strip()


class SourceAthletes(Fournisseur):
    nom = "athletes"
    cle_config = ""  # bloc de config.yaml (athletes: <cle_config>: …)

    def __init__(self, *args, fixtures: dict | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fixtures = fixtures or {}

    def evenements(self, competition, jours_a_venir, jours_resultats):
        return []  # ces sources ne publient pas de calendrier : seulement des athlètes

    def _fixture(self, cle: str):
        cle = f"{self.nom}:{cle}"
        if cle not in self.fixtures:
            raise SourceIndisponible(f"{self.nom} : pas de fixture pour {cle}")
        return self.fixtures[cle]

    def athletes(self, reglages: dict) -> list[dict]:
        """reglages = bloc `athletes` de config.yaml. Lève SourceIndisponible si la source ne répond pas."""
        raise NotImplementedError

    @staticmethod
    def age(annee_naissance, annee_reference: int) -> int | None:
        try:
            a = int(str(annee_naissance)[:4])
        except (TypeError, ValueError):
            return None
        return annee_reference - a if 1900 < a <= annee_reference else None


def fusionner(*listes: list[dict]) -> list[dict]:
    """Un même athlète (sport + nom + nation) vu plusieurs fois : disciplines réunies, meilleur niveau, catégorie senior
    si l'une des listes le dit senior."""
    par_cle: dict[tuple, dict] = {}
    for liste in listes:
        for a in liste:
            cle = (a["sport"], a["nom"].lower(), a["nation"])
            if cle not in par_cle:
                par_cle[cle] = {**a, "disciplines": list(a.get("disciplines") or [])}
                continue
            b = par_cle[cle]
            b["disciplines"] = sorted(set(b["disciplines"]) | set(a.get("disciplines") or []))
            if a["niveau"] == "international":
                b["niveau"] = "international"
            if a["categorie"] == "senior":
                b["categorie"] = "senior"
    return list(par_cle.values())
