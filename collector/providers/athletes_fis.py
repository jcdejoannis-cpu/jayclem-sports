"""Skieurs alpins et fondeurs : listes de points officielles de la FIS (gratuites, publiques).

La page « FIS points lists » d'une discipline donne les fichiers des listes, du plus récent au plus ancien :
    https://assets.fis-ski.com/DB/v2/download/fis-list/ALFP<numéro><saison>F.zip   (CCFP… pour le ski de fond)
Le zip contient des CSV séparés par des tabulations ; on ne lit que deux fichiers :
    …com.csv  les skieurs (Competitorid, Lastname, Firstname, Gender, Birthdate, Nationcode, Skiclub…)
    …pts.csv  leurs points et leur rang mondial par discipline (Competitorid, Disciplinecode, Position)
On garde tous les Français (niveau national ou mieux), et les étrangers bien classés (niveau international).
Ni la date de naissance, ni le club, ni les codes FIS ne sortent d'ici.

Sécurité : le zip est lu en mémoire (taille du téléchargement limitée), seuls les deux fichiers attendus sont ouverts,
après contrôle de leur nom et de leur taille décompressée (protection contre les « bombes zip »).
"""
from __future__ import annotations

import csv
import io
import logging
import re
import zipfile

from .athletes_commun import SourceAthletes, nom_propre
from .base import SourceIndisponible

log = logging.getLogger("collecteur")

TELECHARGEMENTS = "https://assets.fis-ski.com/DB/v2/download/fis-list/"
TAILLE_MAX_ZIP = 15_000_000        # octets téléchargés
TAILLE_MAX_CSV = 30_000_000        # octets décompressés par fichier
TAILLE_MAX_PAGE_LISTES = 8_000_000  # la page des listes fait environ 3,7 Mo (déc. 2026)
ESSAIS_LISTES = 3                  # listes essayées, de la plus récente à la plus ancienne
_CODE_LISTE = re.compile(r"fis-list/([A-Z]{2}FP\d{3,5}F)\.zip")
DISCIPLINES = {"SL": "slalom", "GS": "geant", "SG": "super_g", "DH": "descente", "AC": "combine"}
GENRES = {"M": "hommes", "W": "femmes", "L": "femmes"}


def lire_csv(z: zipfile.ZipFile, suffixe: str) -> list[dict]:
    noms = [i for i in z.infolist() if i.filename.endswith(suffixe) and "/" not in i.filename and ".." not in i.filename]
    if len(noms) != 1:
        raise SourceIndisponible(f"fis : fichier {suffixe} introuvable dans la liste")
    info = noms[0]
    if info.file_size > TAILLE_MAX_CSV:
        raise SourceIndisponible(f"fis : fichier {suffixe} trop gros")
    with z.open(info) as f:
        brut = f.read(TAILLE_MAX_CSV + 1)
    if len(brut) > TAILLE_MAX_CSV:
        raise SourceIndisponible(f"fis : fichier {suffixe} trop gros")
    return list(csv.DictReader(io.StringIO(brut.decode("utf-8", "replace")), delimiter="\t"))


class AthletesFIS(SourceAthletes):
    """Ski alpin. AthletesFISFond (plus bas) lit la liste du ski de fond avec le même code."""
    nom = "fis"
    cle_config = "fis"
    sport = "ski_alpin"
    disciplines = DISCIPLINES

    def _liste(self, page: str) -> bytes:
        if self.hors_ligne:
            return bytes.fromhex(self._fixture("liste"))
        html, _ = self.get_texte(page, TAILLE_MAX_PAGE_LISTES)
        # Les listes de la page vont de la plus récente à la plus ancienne. La FIS annonce parfois une liste
        # avant d'avoir mis son fichier en ligne (404, déc. 2026) : on essaie alors la précédente (3 au plus).
        codes = list(dict.fromkeys(_CODE_LISTE.findall(html)))[:ESSAIS_LISTES]
        if not codes:
            raise SourceIndisponible("fis : aucune liste de points sur la page")
        for i, code in enumerate(codes):
            try:
                return self.get_octets(TELECHARGEMENTS + code + ".zip", TAILLE_MAX_ZIP)
            except SourceIndisponible:
                if i == len(codes) - 1:
                    raise
                log.info("%s : liste %s pas encore disponible, essai de la précédente", self.nom, code)
        raise SourceIndisponible("fis : aucune liste de points disponible")  # pas atteint

    def athletes(self, reglages: dict) -> list[dict]:
        r = reglages.get(self.cle_config) or {}
        try:
            z = zipfile.ZipFile(io.BytesIO(self._liste(r["page"])))
        except zipfile.BadZipFile:
            raise SourceIndisponible("fis : fichier de liste illisible") from None
        skieurs = lire_csv(z, "com.csv")
        points = lire_csv(z, "pts.csv")
        rangs: dict[str, dict[str, int]] = {}
        for p in points:
            disc = self.disciplines.get((p.get("Disciplinecode") or "").strip())
            try:
                position = int(p.get("Position") or 0)
            except ValueError:
                continue
            if disc and position > 0:
                rangs.setdefault((p.get("Competitorid") or "").strip(), {})[disc] = position
        annee = self.maintenant.year
        seuil = int(r.get("rang_international", 100))
        age_min = int(reglages.get("age_min", 16))
        junior_max = int(r.get("age_junior_max", 20))
        sortie = []
        for s in skieurs:
            nation = (s.get("Nationcode") or "").strip()
            mes_rangs = rangs.get((s.get("Competitorid") or "").strip(), {})
            meilleur = min(mes_rangs.values(), default=None)
            international = meilleur is not None and meilleur <= seuil
            if nation != "FRA" and not international:
                continue  # étrangers : seulement le niveau international
            age = self.age(s.get("Birthdate"), annee)
            if age is not None and age < age_min:
                continue
            genre = GENRES.get((s.get("Gender") or "").strip())
            nom = nom_propre(s.get("Lastname"), s.get("Firstname"))
            if not genre or not nom or not mes_rangs:
                continue  # sans point FIS dans aucune discipline : pas classé
            sortie.append({
                "sport": self.sport, "nom": nom, "nation": nation, "genre": genre,
                "categorie": "junior" if age is not None and age <= junior_max else "senior",
                "niveau": "international" if international else "national",
                "disciplines": sorted(mes_rangs),
            })
        log.info("%s : %d skieurs gardés sur %d", self.nom, len(sortie), len(skieurs))
        return sortie


class AthletesFISFond(AthletesFIS):
    """Ski de fond (ski nordique) : distance (DI) et sprint (SP) donnent la même discipline « fond »."""
    nom = "fis_fond"
    cle_config = "fis_fond"
    sport = "ski_nordique"
    disciplines = {"DI": "fond", "SP": "fond"}
