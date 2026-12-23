"""« Ajouter à mon agenda » : contenu des fichiers .ics."""
import re

import agenda
import build
from test_build import construire, ecrire

GENERE = "2026-12-23T12:00:00Z"
MATCH = {"id": "ffhg:77871", "type": "match", "sport": "hockey", "competition": "Ligue Magnus", "competition_id": "magnus", "statut": "a_venir",
         "debut": "2026-12-28T19:00:00Z", "domicile": "Dragons de Rouen", "exterieur": "Rapaces de Gap", "ville_domicile": "Rouen", "lieu": None,
         "tv": [{"chaine": "Sport en France", "acces": "gratuit", "url": None, "confirme": False}]}


def lire(texte):
    """Déplie les lignes, puis renvoie {propriété: valeur} (la première de chaque)."""
    d = {}
    for l in texte.replace("\r\n ", "").split("\r\n"):
        cle, _, v = l.partition(":")
        d.setdefault(cle, v)
    return d


def test_match_avec_heure():
    t = agenda.ics(MATCH, GENERE)
    d = lire(t)
    assert (d["DTSTART"], d["DTEND"]) == ("20261228T190000Z", "20261228T210000Z")
    assert d["SUMMARY"] == "Dragons de Rouen – Rapaces de Gap" and d["LOCATION"] == "Rouen"
    assert "Sport en France (gratuit)" in d["DESCRIPTION"] and "à vérifier" in d["DESCRIPTION"]
    assert d["TRIGGER"] == "-PT1H"
    assert all(len(l.encode()) <= 75 for l in t.split("\r\n")) and "\n" not in t.replace("\r\n", "")


def test_sans_heure_et_plusieurs_jours():
    d = lire(agenda.ics({**MATCH, "debut": "2027-02-06T00:00:00Z"}, GENERE))
    assert (d["DTSTART;VALUE=DATE"], d["DTEND;VALUE=DATE"]) == ("20270206", "20270207")
    assert d["SUMMARY"].endswith("(heure à confirmer)") and "TRIGGER" not in d
    tour = {"id": "cal:tour", "type": "epreuve", "nom": "Tour d'Italie", "competition": "Grands Tours", "statut": "a_venir", "tv": [],
            "debut": "2027-05-08T00:00:00Z", "fin": "2027-05-30T00:00:00Z", "date_confirmee": False, "ville": None, "pays": "ITA"}
    d = lire(agenda.ics(tour, GENERE))
    assert (d["DTSTART;VALUE=DATE"], d["DTEND;VALUE=DATE"]) == ("20270508", "20270531") and "(date à confirmer)" in d["SUMMARY"]


def test_grand_prix_a_l_heure_de_la_course():
    gp = {"id": "f1:2027-1", "type": "epreuve", "nom": "Grand Prix de Bahreïn", "competition": "F1", "statut": "a_venir", "tv": [], "date_confirmee": True,
          "debut": "2027-03-12T11:30:00Z", "fin": "2027-03-14T15:00:00Z", "ville": "Sakhir", "pays": "BHR",
          "etapes": [{"nom": "Qualifications", "date": "2027-03-13T16:00:00Z"}, {"nom": "Course", "date": "2027-03-14T15:00:00Z"}]}
    d = lire(agenda.ics(gp, GENERE))
    assert d["DTSTART"] == "20270314T150000Z"
    assert "Qualifications : 13/03 à 17 h 00" in d["DESCRIPTION"]  # heure de Paris


def test_nom_piege_ne_peut_pas_ajouter_de_ligne():
    t = agenda.ics({**MATCH, "domicile": "A;B,C\\D\r\nATTENDEE:mailto:pirate", "exterieur": "É" * 90}, GENERE)
    assert not re.search(r"^ATTENDEE", t, re.M) and t.count("BEGIN:VEVENT") == 1
    assert lire(t)["SUMMARY"].startswith("A\\;B\\,C\\\\D")
    assert agenda.nom_fichier("../../x:y.z") == "______x_y_z.ics"


def test_un_fichier_par_evenement_a_venir(tmp_path):
    (tmp_path / "agenda").mkdir()
    (tmp_path / "agenda" / "ancien.ics").write_text("x")
    d = construire()
    index = ecrire(d, tmp_path)
    attendus = {agenda.nom_fichier(e["id"]) for e in d["evenements"] if e["statut"] == "a_venir"}
    assert {f.name for f in (tmp_path / "agenda").glob("*.ics")} == attendus and index["agenda"] == len(attendus) > 0


# --- « Suivre dans mon calendrier » : un calendrier par équipe
def blocs(texte):
    return [lire(b) for b in texte.split("BEGIN:VEVENT\r\n")[1:]]


def test_calendrier_equipe_score_report_annulation():
    joue = {**MATCH, "id": "ffhg:1", "statut": "termine", "debut": "2026-12-01T19:00:00Z", "score_domicile": 0, "score_exterieur": 3}
    reporte = {**MATCH, "id": "ffhg:2", "statut": "reporte", "debut": "2026-12-20T23:30:00Z"}
    annule = {**MATCH, "id": "ffhg:3", "statut": "annule", "debut": "2026-12-21T19:00:00Z"}
    t = agenda.ics_equipe("Rapaces; de Gap\r\nATTENDEE:x", [MATCH, annule, reporte, joue], GENERE)
    assert "\r\nX-WR-CALNAME:Rapaces\\; de Gap \\nATTENDEE:x\r\n" in t and "REFRESH-INTERVAL;VALUE=DURATION:PT3H" in t
    assert t.count("BEGIN:VCALENDAR") == t.count("END:VCALENDAR") == 1
    assert all(len(l.encode()) <= 75 for l in t.split("\r\n"))
    un, deux, trois, quatre = blocs(t)  # du plus ancien au plus lointain
    assert un["SUMMARY"] == "Dragons de Rouen 0–3 Rapaces de Gap" and "TRIGGER" not in un
    assert deux["SUMMARY"] == "Reporté : Dragons de Rouen – Rapaces de Gap" and "TRIGGER" not in deux
    assert deux["DTSTART;VALUE=DATE"] == "20261221" and deux["DTEND;VALUE=DATE"] == "20261222"  # le jour de Paris
    assert trois["STATUS"] == "CANCELLED" and trois["SUMMARY"].startswith("Annulé : ") and "TRIGGER" not in trois
    assert quatre["SUMMARY"] == "Dragons de Rouen – Rapaces de Gap" and quatre["TRIGGER"] == "-PT1H" and "STATUS" not in quatre


def test_un_calendrier_par_equipe(tmp_path):
    dossier = tmp_path / "agenda" / "equipes"
    dossier.mkdir(parents=True)
    (dossier / "ancien.ics").write_text("x")
    d = construire()
    index = ecrire(d, tmp_path)
    matchs = [e for e in d["evenements"] if e["type"] == "match"]
    attendus = {agenda.nom_fichier(q["id"]) for q in index["equipes"]} | {agenda.nom_fichier(e["edf"]) for e in matchs if e.get("edf")}
    assert {f.name for f in dossier.iterdir()} == attendus and index["agenda_equipes"] == len(attendus) > 0
    for q in index["equipes"]:  # tous les matchs de l'équipe, et aucun autre (hommes et femmes séparés)
        siens = {f"{e['id']}@jayclem-sports" for e in matchs
                 if e["sport"] == q["sport"] and q["nom"] in (e["domicile"], e["exterieur"]) and (e["genre"] == "femmes") == (q["genre"] == "femmes")}
        lus = [b["UID"] for b in blocs((dossier / agenda.nom_fichier(q["id"])).read_bytes().decode())]
        assert len(lus) == len(set(lus)) and set(lus) == siens


def test_equipes_masculine_et_feminine_separees():
    femmes = {**MATCH, "id": "x:1", "genre": "femmes"}
    r = build.matchs_par_equipe([{**MATCH, "genre": "hommes"}, femmes])
    assert r["hockey:rapaces-de-gap"][1][0]["id"] == "ffhg:77871" and r["hockey:rapaces-de-gap-f"][1] == [femmes]
    assert r["hockey:rapaces-de-gap-f"][0] == "Rapaces de Gap (femmes)"
