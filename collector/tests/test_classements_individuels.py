"""Classements généraux des Coupes du monde : biathlon (IBU), ski (FIS), cyclocross (UCI). Fausses données, noms inventés."""
import json
from datetime import datetime, timezone

import pytest
import yaml

import build
import validate
from providers.base import SourceIndisponible, tableau_general
from providers.fis_resultats import FISResultats, lignes_general
from providers.ibu_biathlon import IBUBiathlon
from providers.uci_resultats import UCIResultats

MAINTENANT = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
CONFIG = yaml.safe_load((build.ICI / "config.yaml").read_text(encoding="utf-8"))
COMPETITIONS = {c["id"]: c for c in CONFIG["competitions"]}
SOURCES = {"biathlon_cdm": IBUBiathlon, "cyclocross_cdm": UCIResultats, **{c: FISResultats for c in ("ski_alpin_cdm", "fond_cdm", "saut_cdm", "combine_cdm")}}
FEMMES_AL = "fis:alpine-skiing/cup-standings.html?sectorcode=AL&seasoncode=2027&cupcode=WC&disciplinecode=ALL&gendercode=W"
FEMMES_IBU = "ibu:CupResults?CupId=BT2627SWRLCP__SWTS"


def lire(comp_id, fixtures=None, maintenant=MAINTENANT):
    f = SOURCES[comp_id](hors_ligne=True, fixtures=fixtures or build.charger_fixtures())
    f.maintenant = maintenant
    brut = f.classements(COMPETITIONS[comp_id])
    return validate.classement(brut) if brut else None


def lignes(classement, i=0):
    return [(l["rang"], l["nom"], l["nation"], l["points"]) for l in classement["tableaux"][i]["lignes"]]


def test_config():
    assert {c for c, x in COMPETITIONS.items() if x.get("type") == "epreuve" and x.get("classement")} == {*SOURCES, "f1"}


def test_biathlon():
    c = lire("biathlon_cdm")
    assert c["saison"] == "2026-27" and [t["titre"] for t in c["tableaux"]] == ["Femmes", "Hommes"]
    femmes = lignes(c)
    assert femmes[2:5] == [(3, "Camille Roussel", "FRA", 380), (4, "Léa Boyer", "FRA", 305), (4, "Elin Nordin", "SWE", 305)]  # ex æquo
    assert len(femmes) == 31 and femmes[-1][:2] == (41, "Camille Fictive")  # les 30 premières, puis les Françaises
    assert lignes(c, 1)[1][:2] == (2, "Hugo Marchand")


def test_ski_alpin():
    c = lire("ski_alpin_cdm")
    assert lignes(c) == [(1, "Léa Essai", "FRA", 1058), (2, "Maria Rosa D'Exemple", "ITA", 940), (3, "Romane Mirande", "FRA", 610)]  # sans point : ignorée
    assert lignes(c, 1)[0] == (1, "Jonas Exemple", "NOR", 1626) and lignes(c, 1)[-1] == (57, "Alexis Fictif", "FRA", 12)


def test_un_genre_sans_classement():
    assert [t["titre"] for t in lire("saut_cdm")["tableaux"]] == ["Femmes"]


def test_cyclocross():
    c = lire("cyclocross_cdm")
    assert lignes(c) == [(1, "Sara Exemple", "ITA", 175), (2, "Lucinda Van Der Test", "NED", 117), (3, "Hélène Fictive", "FRA", 90)]
    assert [l[0] for l in lignes(c, 1)] == [1, 1]


def test_les_noms_sont_ceux_des_athletes():
    """Sinon un athlète favori ne serait pas reconnu dans le classement."""
    fixtures = build.charger_fixtures()
    for comp_id, noms in {"biathlon_cdm": {"Camille Fictive"}, "ski_alpin_cdm": {"Alexis Fictif", "Léa Essai"}}.items():
        classes = {l["nom"] for t in lire(comp_id, fixtures)["tableaux"] for l in t["lignes"]}
        assert noms <= classes


def test_rien_de_personnel():
    texte = json.dumps([lire(c) for c in SOURCES if c != "combine_cdm"], ensure_ascii=False)
    for interdit in ("Birth", "755478", "UciId", "1000000000", "IBUId", "BTFRA", "competitorid", "EQUIPE", "Ages"):
        assert interdit not in texte


@pytest.mark.parametrize("comp_id", ["biathlon_cdm", "ski_alpin_cdm"])
def test_une_autre_saison_ne_reprend_pas_l_ancien_classement(comp_id):
    """En juillet, la nouvelle saison commence : ses pages n'existent pas dans les fausses données, l'ancienne n'est jamais relue."""
    with pytest.raises(SourceIndisponible):
        lire(comp_id, maintenant=datetime(2027, 7, 15, tzinfo=timezone.utc))


def test_avant_la_premiere_course():
    vide = {**build.charger_fixtures(), FEMMES_IBU: {"Rows": []}, FEMMES_IBU.replace("SWTS", "SMTS"): {"Rows": None}}
    assert lire("biathlon_cdm", vide) is None


@pytest.mark.parametrize("cle, comp_id, abimer", [
    (FEMMES_IBU, "biathlon_cdm", lambda d: {"Rows": d["Rows"][:2] + [{"Rank": "x"}]}),
    (FEMMES_IBU, "biathlon_cdm", lambda d: {"Rows": "panne"}),
    (FEMMES_AL, "ski_alpin_cdm", lambda d: d.replace("country__name-short", "autre-nom", 1)),
    (FEMMES_AL, "ski_alpin_cdm", lambda d: d.replace(">940<", ">94O<")),
    ("uci:general-415-472", "cyclocross_cdm", lambda d: {"data": [{**d["data"][0], "Points": None}]}),
    ("uci:general-415-472", "cyclocross_cdm", lambda d: {"erreur": 1}),
])
def test_source_qui_change(cle, comp_id, abimer):
    """Une ligne illisible : pas de classement à trous, le dernier publié sera repris."""
    fixtures = build.charger_fixtures()
    fixtures[cle] = abimer(fixtures[cle])
    with pytest.raises(SourceIndisponible):
        lire(comp_id, fixtures)


def test_nom_piege_rejete():
    fixtures = build.charger_fixtures()
    fixtures[FEMMES_AL] = fixtures[FEMMES_AL].replace("MIRANDE Romane", "&lt;img src=x onerror=alert(1)&gt;")
    with pytest.raises((SourceIndisponible, validate.DonneeInvalide)):
        lire("ski_alpin_cdm", fixtures)


def test_page_inattendue():
    assert lignes_general("<html>maintenance</html>") == []


def test_soixante_lignes_au_plus():
    beaucoup = [{"rang": i, "nom": f"Test {i}", "nation": "FRA", "points": 1} for i in range(1, 200)]
    assert len(tableau_general("Hommes", beaucoup, "test")["lignes"]) == 60 and tableau_general("Hommes", [], "test") is None


def test_athletes_du_classement_dans_la_recherche():
    """Un sauteur ou une fondeuse classés, mais absents des listes officielles, peuvent être mis en favori."""
    sports = {}
    build.ajouter_athletes_des_resultats(sports, [], {"fond_cdm": lire("fond_cdm"), "ski_alpin_cdm": lire("ski_alpin_cdm")}, CONFIG["competitions"])
    assert [(a["nom"], a["genre"], a["disciplines"]) for a in sports["ski_nordique"] if a["nom"] == "Lars Nouveau"] == [("Lars Nouveau", "hommes", ["fond"])]
    assert "ski_alpin" not in sports
