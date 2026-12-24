"""« Ajouter à mon agenda » : un petit fichier de calendrier (.ics, norme RFC 5545) par événement à venir ;
« Suivre dans mon calendrier » : un calendrier par équipe, que le téléphone relit tout seul (abonnement « webcal »).

Pourquoi un vrai fichier sur le site, et pas un fichier fabriqué par le téléphone : une appli installée sur l'écran d'accueil d'un
iPhone gère mal les fichiers fabriqués sur place ; un lien https vers un .ics est la façon la plus sûre de proposer « Ajouter au calendrier ».

Sécurité : les textes sont déjà passés par validate.py ; ici, « \\ ; , » et les retours à la ligne sont échappés, pour qu'aucun nom
ne puisse ajouter une ligne au calendrier. Le nom du fichier ne contient que des lettres, des chiffres, « _ » et « - ».
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

DUREE = timedelta(hours=2)
RAPPEL = "-PT1H"
RELECTURE = "PT3H"  # le robot passe toutes les 3 h ; simple conseil, le téléphone relit quand il veut
PARIS = ZoneInfo("Europe/Paris")


def nom_fichier(ident: str) -> str:
    """« ffhg:77871 » -> « ffhg_77871.ics ». Même règle dans l'appli (app/js/composants.js, lienAgenda)."""
    return re.sub(r"[^a-z0-9_-]", "_", ident) + ".ics"


def _texte(s) -> str:
    s = re.sub(r"[\x00-\x09\x0b-\x1f\x7f]", " ", str(s))
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _plier(ligne: str) -> str:
    """Une ligne fait 75 octets au plus : la suite va à la ligne suivante, après une espace, sans couper un caractère accentué."""
    morceaux, courant, taille = [], "", 0
    for c in ligne:
        n = len(c.encode("utf-8"))
        if taille + n > 74:
            morceaux.append(courant)
            courant, taille = "", 1
        courant += c
        taille += n
    return "\r\n ".join([*morceaux, courant])


def _date(iso: str) -> datetime:
    return datetime.fromisoformat(iso.replace("Z", "+00:00"))


def _horaire(e: dict) -> tuple[datetime, datetime | None, bool]:
    """(début, fin, journée entière). Un Grand Prix est noté à l'heure de la course ; sans heure publiée : la journée entière."""
    course = next((s for s in e.get("etapes") or [] if s.get("nom") == "Course" and not s["date"].endswith("T00:00:00Z")), None)
    if course:
        return _date(course["date"]), _date(course["date"]) + DUREE, False
    debut, fin = _date(e["debut"]), _date(e["fin"]) if e.get("fin") else None
    plusieurs_jours = bool(fin and fin.date() != debut.date())
    if plusieurs_jours or e["debut"].endswith("T00:00:00Z"):
        return debut, (fin or debut) + timedelta(days=1), True  # la fin d'une journée entière est le lendemain
    return debut, fin if fin and fin > debut else debut + DUREE, False


def _description(e: dict) -> str:
    lignes = [e["competition"]]
    seances = [s for s in e.get("etapes") or [] if s.get("nom") and not s["date"].endswith("T00:00:00Z")]
    lignes += [f"{s['nom']} : {_date(s['date']).astimezone(PARIS):%d/%m à %H h %M}" for s in seances]
    if e.get("tv"):
        acces = {"gratuit": " (gratuit)", "payant": " (payant)"}
        partiel = ", certains matchs" if e["type"] == "match" else ", certaines courses"
        lignes.append("TV : " + " ; ".join(c["chaine"] + acces.get(c["acces"], "") + (partiel if c.get("partiel") else "") for c in e["tv"])
                      + ("" if all(c.get("confirme") for c in e["tv"]) else ", à vérifier auprès de la chaîne"))
    lignes.append("L'horaire peut changer : vérifiez dans JayClem Sports.")
    return "\n".join(lignes)


def _evenement(e: dict, genere: str) -> list[str]:
    """Les lignes VEVENT d'un événement validé. Match joué : le score, sans rappel ; reporté : la journée entière."""
    debut, fin, journee = _horaire(e)
    if e["statut"] == "reporte" and not journee:
        jour = debut.astimezone(PARIS)
        debut, fin, journee = jour, jour + timedelta(days=1), True
    titre = f"{e['domicile']} – {e['exterieur']}" if e["type"] == "match" else e["nom"]
    if e["type"] == "epreuve" and not e.get("date_confirmee", True):
        titre += " (date à confirmer)"
    elif e["statut"] == "termine" and e.get("score_domicile") is not None and e.get("score_exterieur") is not None:
        titre = f"{e['domicile']} {e['score_domicile']}–{e['score_exterieur']} {e['exterieur']}"
    elif e["statut"] in ("reporte", "annule"):
        titre = ("Reporté : " if e["statut"] == "reporte" else "Annulé : ") + titre
    elif e["type"] == "match" and journee and e["statut"] == "a_venir":
        titre += " (heure à confirmer)"
    lieu = ", ".join(x for x in ((e.get("lieu"), e.get("ville_domicile")) if e["type"] == "match" else (e.get("ville"), e.get("pays"))) if x)
    if journee:
        dates = [f"DTSTART;VALUE=DATE:{debut:%Y%m%d}", f"DTEND;VALUE=DATE:{fin:%Y%m%d}", "TRANSP:TRANSPARENT"]
    else:
        dates = [f"DTSTART:{debut:%Y%m%dT%H%M%SZ}", f"DTEND:{fin:%Y%m%dT%H%M%SZ}"]
    lignes = ["BEGIN:VEVENT",
              f"UID:{_texte(e['id'])}@jayclem-sports", f"DTSTAMP:{_date(genere).astimezone(timezone.utc):%Y%m%dT%H%M%SZ}", *dates,
              f"SUMMARY:{_texte(titre)}", *([f"LOCATION:{_texte(lieu)}"] if lieu else []), f"DESCRIPTION:{_texte(_description(e))}",
              *(["STATUS:CANCELLED"] if e["statut"] == "annule" else [])]
    if not journee and e["statut"] == "a_venir":
        lignes += ["BEGIN:VALARM", "ACTION:DISPLAY", f"DESCRIPTION:{_texte(titre)}", f"TRIGGER:{RAPPEL}", "END:VALARM"]
    return [*lignes, "END:VEVENT"]


def _calendrier(entete: list[str], evenements: list[dict], genere: str) -> str:
    lignes = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//JayClem Sports//FR", "CALSCALE:GREGORIAN", "METHOD:PUBLISH", *entete]
    for e in evenements:
        lignes += _evenement(e, genere)
    return "\r\n".join(_plier(l) for l in [*lignes, "END:VCALENDAR"]) + "\r\n"


def ics(e: dict, genere: str) -> str:
    """Le contenu du fichier .ics d'un événement validé."""
    return _calendrier([], [e], genere)


def ics_equipe(nom: str, matchs: list[dict], genere: str) -> str:
    """Le calendrier d'une équipe : ses matchs à venir et ses résultats, du plus ancien au plus lointain."""
    entete = [f"X-WR-CALNAME:{_texte(nom)}", f"REFRESH-INTERVAL;VALUE=DURATION:{RELECTURE}", f"X-PUBLISHED-TTL:{RELECTURE}"]
    return _calendrier(entete, sorted(matchs, key=lambda e: (e["debut"], e["id"])), genere)


def ecrire(evenements: list[dict], genere: str, dossier: Path) -> int:
    """Écrit un fichier par événement à venir et retire ceux des collectes précédentes. Renvoie le nombre de fichiers."""
    dossier.mkdir(parents=True, exist_ok=True)
    for ancien in dossier.glob("*.ics"):
        ancien.unlink()
    a_venir = [e for e in evenements if e["statut"] == "a_venir"]
    for e in a_venir:
        (dossier / nom_fichier(e["id"])).write_bytes(ics(e, genere).encode("utf-8"))
    return len(a_venir)


def ecrire_equipes(equipes: dict[str, tuple[str, list[dict]]], genere: str, dossier: Path) -> int:
    """Écrit un calendrier par équipe ({identifiant: (nom, matchs)}) et retire les anciens. Renvoie le nombre de fichiers."""
    dossier.mkdir(parents=True, exist_ok=True)
    for ancien in dossier.glob("*.ics"):
        ancien.unlink()
    for ident, (nom, matchs) in equipes.items():
        (dossier / nom_fichier(ident)).write_bytes(ics_equipe(nom, matchs, genere).encode("utf-8"))
    return len(equipes)
