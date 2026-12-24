"""Heures du saut et du combiné lues dans le programme officiel (PDF) de la FIS. Tous les contacts sont inventés."""
import io
import json
import os
from datetime import date, datetime, timezone

import pytest

import validate
from providers import fis_programme as prog
from providers.fis_resultats import FISResultats

LIEN = "https://assets.fis-ski.com/DB/v2/download/competition-attachment/08d834cc-d788-4f34-ba2c-31c93b359d68.pdf"
BOUTON = f'<div class="drop-btn__item"><span>Event Program (145.23 kb)</span>\n <a href="{LIEN}" target="_blank">x</a></div>'
SAUT = """EVENT PROGRAM
Phone General: +00 1234 567 , E-mail General: contact@exemple.invalid
Chief of Competition Camille Fictive (AUT)
04.01.2027 Event Location Races
14:00 Team Captains’ Meeting press center 5 Jan - WC Women's IND
6 Jan - WC Men's IND
05.01.2027 Event Location Races
12:15 Start Qualification HS 142 5 Jan - QUA Women's IND
14:15 Competition start HS 142 - WOMEN (1st round 30 athlets,
2nd round 20 athlets)
5 Jan - WC Women's IND
16:40 Start Qualification HS 142 5 Jan - QUA Men's IND
06.01.2027 Event Location Races
15:00 Start Trial Round HS 142 6 Jan - WC Men's IND
16:30 Competition start HS 142 6 Jan - WC Men's IND
18:40 Prize Giving Ceremony 6 Jan - WC Men's IND
"""


def cle(j, m, genre, equipe=False, categorie="WC"):
    return (date(2027, m, j), categorie, genre, equipe)


def test_saut_seulement_le_depart_de_la_course():
    h = prog.horaires(SAUT)
    assert h == {cle(5, 1, "femmes"): "14:15", cle(6, 1, "hommes"): "16:30"}  # ni essai, ni qualification, ni podium
    assert not any(x in str(h) for x in ("exemple", "1234", "Fictive"))  # aucun contact


def test_equipe_et_individuel_le_meme_jour():
    h = prog.horaires("23.01.2027 Event Location Races\n13:30 Competition start HS 137 23 Jan - WC Team TE\n"
                      "16:15 Competition start HS 137 23 Jan - WC Men's IND")
    assert h == {cle(23, 1, "mixte", True): "13:30", cle(23, 1, "hommes"): "16:15"}
    assert prog.horaires("16.01.2027 Event Location Races\n16:00 Competition start 16 Jan - WC Men's TE") == {
        cle(16, 1, "hommes", True): "16:00"}


def test_combine_premier_depart_de_la_journee():
    h = prog.horaires("15.01.2027 Event Location Races\n09:00 Start PCR/Qualification 15 Jan - PR Men's PR\n"
                      "14:30 Start for CC Stade 15 Jan - WC Men's MS\n17:45 Start for JP HS97 15 Jan - WC Men's MS")
    assert h == {cle(15, 1, "hommes"): "14:30"}


def test_course_ambigue_ou_incoherente_sans_heure():
    deux = "15.01.2027 Event Location Races\n10:00 Start for JP 15 Jan - WC Men's MS\n12:00 Start for JP 15 Jan - WC Men's GU"
    assert prog.horaires(deux) == {cle(15, 1, "hommes"): None}  # deux courses : laquelle est laquelle ?
    assert prog.horaires("15.01.2027 Event Location Races\n10:00 Competition start 16 Jan - WC Men's IND") == {}  # autre jour
    assert prog.horaires("99.99.2027 Event Location Races\n10:00 Competition start 9 Jan - WC Men's IND") == {}
    assert prog.horaires("15.01.2027 Event Location Races\n99:99 Competition start 15 Jan - WC Men's IND") == {}
    assert prog.horaires("") == {}


def test_fuseaux():
    assert prog.en_utc(date(2027, 1, 23), "16:15", "JPN", "Sapporo") == datetime(2027, 1, 23, 7, 15, tzinfo=timezone.utc)
    assert prog.en_utc(date(2027, 2, 6), "10:00", "USA", "Lake Placid") == datetime(2027, 2, 6, 15, 0, tzinfo=timezone.utc)
    assert prog.en_utc(date(2027, 2, 6), "10:00", "USA", "Ailleurs") is None  # plusieurs fuseaux : on ne devine pas
    assert prog.en_utc(date(2027, 2, 6), "10:00", None, None) is None
    assert prog.en_utc(date(2027, 1, 5), "02:15", "AUT", "X") is None  # heure impossible


def test_lien_seulement_sur_le_site_de_la_fis():
    assert prog.lien_programme("<p>…</p>" + BOUTON) == LIEN
    for faux in (BOUTON.replace("assets.fis-ski.com", "assets.fis-ski.com.exemple.invalid"), BOUTON.replace("https", "http"),
                 BOUTON.replace("/DB/v2", "/../v2"), BOUTON.replace("Event Program", "Media Stats"), ""):
        assert prog.lien_programme(faux) is None


def _pdf(texte="", pages=1):
    """Petit PDF fabriqué : une ligne de texte par page."""
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    w = PdfWriter()
    for _ in range(pages):
        p = w.add_blank_page(600, 800)
        police = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"),
                                   NameObject("/BaseFont"): NameObject("/Helvetica")})
        p[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): w._add_object(police)})})
        flux = DecodedStreamObject()
        flux.set_data(b"BT /F1 12 Tf 14 TL 50 700 Td " + b" ".join(b"(" + l.encode() + b") Tj T*" for l in texte.split("\n")) + b" ET")
        p[NameObject("/Contents")] = w._add_object(flux)
    sortie = io.BytesIO()
    w.write(sortie)
    return sortie.getvalue()


def test_vrai_pdf_lu_a_part():
    texte = prog.texte_du_pdf(_pdf("16.01.2027 Event Location Races\n16:00 Competition start 16 Jan - WC Men's TE"))
    assert prog.horaires(texte) == {cle(16, 1, "hommes", True): "16:00"}
    assert prog.texte_du_pdf(_pdf("page", pages=prog.PAGES_MAX + 5)).count("page") == prog.PAGES_MAX


def test_pdf_piege_ou_abime(monkeypatch):
    for mauvais in (b"", b"<html>", b"%PDF-1.4 n'importe quoi", _pdf("x")[:300], b"%PDF-" + b"0" * prog.TAILLE_MAX_PDF):
        assert prog.texte_du_pdf(mauvais) == ""
    monkeypatch.setattr(prog, "DUREE_MAX", 0.001)  # lecture sans fin : coupée
    assert prog.texte_du_pdf(_pdf("x")) == ""


def test_le_lecteur_de_pdf_ne_recoit_aucune_cle(monkeypatch):
    vu = {}
    monkeypatch.setitem(os.environ, "FOOTBALL_DATA_KEY", "fausse-cle")
    monkeypatch.setattr(prog.subprocess, "run", lambda *a, **k: vu.update(k) or type("R", (), {"returncode": 1, "stdout": b""})())
    prog.texte_du_pdf(b"%PDF-1.4")
    assert "FOOTBALL_DATA_KEY" not in vu["env"] and "fausse-cle" not in str(vu)


def _course(raceid, jour, genre, libelle="Individual Large Hill", iso=""):
    heure = f' data-iso-date="{iso}"' if iso else ""
    return (f'<div class="table-row" id="{raceid}"><a href="results.html?sectorcode=JP&amp;raceid={raceid}">'
            f'<div data-date="{jour}"{heure}>x</div><div>{libelle}</div><div>{libelle}</div><div>WC</div><div>{genre}</div></a></div>')


def _etape(monkeypatch, courses, texte=SAUT, bouton=BOUTON, nation="AUT", secteur="JP"):
    from providers import fis_resultats
    f = FISResultats(hors_ligne=True, fixtures={f"fis:{LIEN}": texte} if texte is not None else {})
    f.maintenant = datetime(2026, 12, 24, 12, tzinfo=timezone.utc)
    page = "".join(fis_resultats._COURSE_DEBUT + c for c in courses) + bouton
    monkeypatch.setattr(f, "_page", lambda chemin: page)
    comp = {"id": "saut_cdm", "nom": "Coupe du monde de saut à ski", "sport": "ski_nordique", "categorie": "coupe_du_monde"}
    return f, f._etape(comp, secteur, "WC", 2027, "1", "Bischofshofen", nation, datetime(2026, 7, 1, tzinfo=timezone.utc))


def test_etape_completee(monkeypatch, caplog):
    caplog.set_level("INFO")
    _, e = _etape(monkeypatch, [_course(1, "2027-01-05", "W"), _course(2, "2027-01-06", "M")])
    assert [x["debut"] for x in e] == ["2027-01-05T13:15:00Z", "2027-01-06T15:30:00Z"] and {x["statut"] for x in e} == {"a_venir"}
    for x in e:
        validate.evenement(x)
    assert not any(m in json.dumps(e) + caplog.text for m in ("exemple.invalid", "1234 567", "Fictive"))


def test_heure_de_la_page_prioritaire(monkeypatch):
    f, e = _etape(monkeypatch, [_course(1, "2027-01-05", "W", iso="2027-01-05T15:00:00+01:00")])
    assert e[0]["debut"] == "2027-01-05T14:00:00Z" and f._programmes == 0  # programme même pas lu


@pytest.mark.parametrize("options", [{"texte": None}, {"texte": "illisible"}, {"bouton": ""}, {"nation": "USA"}, {"secteur": "CC"}])
def test_sans_programme_la_course_reste_sans_heure(monkeypatch, options):
    _, e = _etape(monkeypatch, [_course(1, "2027-01-05", "W")], **options)
    assert [x["debut"] for x in e] == ["2027-01-05T00:00:00Z"]


def test_deux_courses_semblables_ou_trop_lointaines_sans_heure(monkeypatch):
    _, e = _etape(monkeypatch, [_course(1, "2027-01-05", "W"), _course(2, "2027-01-05", "W")])
    assert {x["debut"] for x in e} == {"2027-01-05T00:00:00Z"}
    f, e = _etape(monkeypatch, [_course(1, "2027-03-20", "W")])
    assert e[0]["debut"] == "2027-03-20T00:00:00Z" and f._programmes == 0
