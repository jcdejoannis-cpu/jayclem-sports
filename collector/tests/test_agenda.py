"""« Ajouter à mon agenda » : contenu des fichiers .ics."""
import re

import agenda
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
    assert {f.name for f in (tmp_path / "agenda").iterdir()} == attendus and index["agenda"] == len(attendus) > 0
