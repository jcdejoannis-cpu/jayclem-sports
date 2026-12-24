"""Heures du saut à ski et du combiné nordique, lues dans le programme officiel (PDF « Event Program ») joint par la FIS.

La page de la FIS ne donne l'heure que peu avant la course ; le programme la donne des semaines avant, en heure locale :
    05.01.2027 Event Location Races
    14:15 Competition start HS 142 - WOMEN (1st round 30 athlets,
    5 Jan - WC Women's IND
Seules les heures en sortent : le PDF contient aussi les téléphones et e-mails des organisateurs, jamais gardés ni journalisés.

Un PDF vient de l'extérieur : il est lu dans un programme à part (sans les clés du robot, mémoire et durée limitées), et
la moindre anomalie donne « pas d'heure ». Ce fichier est aussi ce programme à part : il n'importe donc rien du projet.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo

TAILLE_MAX_PDF = 5_000_000
PAGES_MAX = 12
TEXTE_MAX = 200_000
DUREE_MAX = 20            # secondes
MEMOIRE_MAX = 1_000_000_000

_LIEN = re.compile(r'<span>\s*Event Program\b[^<]{0,40}</span>\s*<a href="'
                   r'(https://assets\.fis-ski\.com/DB/v2/download/competition-attachment/[0-9a-f-]{36}\.pdf)"')
_JOUR = re.compile(r"^(\d{2})\.(\d{2})\.(\d{4})\s+Event\s+Location")
_LIGNE = re.compile(r"^(\d{2}):(\d{2})\s+(.*)$")
_DEPART = re.compile(r"^(?:Competition start|Start for (?:JP|CC))\b")  # ni essai, ni entraînement, ni qualification, ni PCR
MOIS = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")
_COURSE = re.compile(rf"\b(\d{{1,2}}) ({'|'.join(MOIS)})[a-z]* - (WC|WSC) (\S+) ([A-Z]{{2,3}})\b")
GENRES = {"Women's": "femmes", "Men's": "hommes", "Team": "mixte", "Mixed": "mixte"}
TYPES_EQUIPE = {"TE", "TS", "TN", "TL", "TF"}

# Pays à un seul fuseau. États-Unis, Canada, Russie, Kazakhstan… : par ville, sinon pas d'heure.
FUSEAUX = {
    "AUT": "Europe/Vienna", "CHN": "Asia/Shanghai", "CZE": "Europe/Prague", "EST": "Europe/Tallinn", "FIN": "Europe/Helsinki",
    "FRA": "Europe/Paris", "GER": "Europe/Berlin", "ITA": "Europe/Rome", "JPN": "Asia/Tokyo", "KOR": "Asia/Seoul",
    "NOR": "Europe/Oslo", "POL": "Europe/Warsaw", "ROU": "Europe/Bucharest", "SLO": "Europe/Ljubljana",
    "SUI": "Europe/Zurich", "SVK": "Europe/Bratislava", "SWE": "Europe/Stockholm", "TUR": "Europe/Istanbul",
}
FUSEAUX_VILLES = {("USA", "lake placid"): "America/New_York"}


def lien_programme(page: str) -> str | None:
    """Adresse du programme sur la page d'une étape (serveur de fichiers de la FIS, et lui seul)."""
    trouve = _LIEN.search(page)
    return trouve.group(1) if trouve else None


def texte_du_pdf(pdf: bytes) -> str:
    """Texte du PDF, lu dans un programme à part. '' au moindre problème (abîmé, trop gros, trop long à lire…)."""
    if not pdf.startswith(b"%PDF-") or len(pdf) > TAILLE_MAX_PDF:
        return ""
    environnement = {k: os.environ[k] for k in ("PATH", "LD_LIBRARY_PATH") if k in os.environ}  # aucune clé du robot
    try:
        r = subprocess.run([sys.executable, "-I", os.path.abspath(__file__)], input=pdf, capture_output=True,
                           timeout=DUREE_MAX, env=environnement, check=False)
    except (OSError, subprocess.SubprocessError):
        return ""
    return r.stdout.decode("utf-8", "replace")[:TEXTE_MAX] if r.returncode == 0 else ""


def horaires(texte: str) -> dict[tuple, str | None]:
    """{(jour, catégorie, genre, par équipes): « HH:MM » du premier départ}, en heure locale ; None si deux types de course
    différents se partagent la même clé (on ne sait pas laquelle est laquelle)."""
    jour, departs, courant = None, [], None  # departs : [jour, heure, texte]
    for ligne in texte.replace("’", "'").splitlines():  # « Men’s » selon la police du PDF
        ligne = ligne.strip()
        if m := _JOUR.match(ligne):
            courant = None
            try:
                jour = date(int(m[3]), int(m[2]), int(m[1]))
            except ValueError:
                jour = None
        elif m := _LIGNE.match(ligne):
            courant = None
            if jour and int(m[1]) < 24 and int(m[2]) < 60 and _DEPART.match(m[3]):
                courant = [jour, f"{m[1]}:{m[2]}", m[3]]
                departs.append(courant)
        elif courant and len(courant[2]) < 400:
            courant[2] += " " + ligne  # la course est souvent écrite sur la ligne suivante
    trouves: dict[tuple, set] = {}
    for quand, heure, contenu in departs:
        for j, mois, categorie, genre, sorte in _COURSE.findall(contenu):
            if genre in GENRES and (int(j), MOIS.index(mois) + 1) == (quand.day, quand.month):
                cle = (quand, categorie, GENRES[genre], sorte in TYPES_EQUIPE)
                trouves.setdefault(cle, set()).add((sorte, heure))
    return {cle: min(h for _, h in v) if len({s for s, _ in v}) == 1 else None for cle, v in trouves.items()}


def en_utc(jour: date, heure: str, nation: str | None, ville: str | None) -> datetime | None:
    """Heure locale -> UTC. None si le fuseau n'est pas certain, ou si l'heure est impossible pour une course (avant 6 h)."""
    fuseau = FUSEAUX.get(nation or "") or FUSEAUX_VILLES.get((nation, (ville or "").lower()))
    if not fuseau or int(heure[:2]) < 6:
        return None
    return datetime(jour.year, jour.month, jour.day, int(heure[:2]), int(heure[3:]), tzinfo=ZoneInfo(fuseau)).astimezone(timezone.utc)


def _programme_a_part() -> int:
    """Le PDF arrive sur l'entrée, son texte part sur la sortie. Aucun message d'erreur n'est écrit."""
    import io
    import logging
    import resource

    resource.setrlimit(resource.RLIMIT_AS, (MEMOIRE_MAX, MEMOIRE_MAX))
    logging.disable(logging.CRITICAL)
    try:
        from pypdf import PdfReader
        lecteur = PdfReader(io.BytesIO(sys.stdin.buffer.read(TAILLE_MAX_PDF + 1)))
        pages = [lecteur.pages[i].extract_text() for i in range(min(len(lecteur.pages), PAGES_MAX))]
        sys.stdout.buffer.write("\n".join(pages)[:TEXTE_MAX].encode("utf-8", "replace"))
    except Exception:  # noqa: BLE001 — un PDF abîmé peut tout provoquer : le robot continue sans cette heure
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(_programme_a_part())
