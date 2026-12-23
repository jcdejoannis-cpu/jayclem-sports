"""Étape 16 : Six Nations 2027, calendrier F1 de l'an prochain (ESPN) et grands championnats de natation (World Aquatics)."""
import json

import build
import pytest
from providers.base import SourceIndisponible
from providers.jolpica_f1 import JolpicaF1, sans_sponsor
from providers.world_aquatics import WorldAquatics, nom_course
from test_build import MAINTENANT, construire

F1 = {"id": "f1", "nom": "Championnat du monde de F1", "source": "jolpica"}
ESPN_2027 = "espn:racing/f1:2027"


# --- Six Nations -----------------------------------------------------------------
def test_six_nations_une_source_hors_fenetre_ne_bloque_pas_la_suivante():
    """ESPN (« complet ») n'a que la saison passée : TheSportsDB doit rester consulté, avec les noms en français."""
    matchs = [m for m in construire()["matchs"] if m["competition_id"] == "six_nations"]
    assert [(m["domicile"], m["exterieur"], m["source"]) for m in matchs] == [("France", "Irlande", "thesportsdb")]
    assert matchs[0]["edf"] == "edf-rugby-h" and matchs[0]["debut"].startswith("2027-02-06")


# --- F1 ----------------------------------------------------------------------------
def _f1(fixtures):
    f = JolpicaF1(hors_ligne=True, fixtures=fixtures)
    f.maintenant = MAINTENANT
    return {e["nom"]: e for e in f.evenements(F1, None, 183) if e["debut"].startswith("2027")}


@pytest.mark.parametrize("reponse", [None, {"MRData": {"RaceTable": {"Races": []}}}])
def test_f1_calendrier_suivant_lu_chez_espn(reponse):
    fixtures = {k: v for k, v in build.charger_fixtures().items() if k != "jolpica:2027.json"}
    if reponse:
        fixtures["jolpica:2027.json"] = reponse
    gps = _f1(fixtures)
    assert set(gps) == {"Grand Prix du Portugal", "Grand Prix de Las Vegas"}   # sans sponsor ; sans course : ignoré
    vegas = gps["Grand Prix de Las Vegas"]
    assert [x["nom"] for x in vegas["etapes"]] == ["Essais libres 1", "Qualifications sprint", "Sprint", "Qualifications", "Course"]
    assert (vegas["ville"], vegas["pays"], vegas["statut"], vegas["fin"]) == ("Las Vegas", "USA", "a_venir", "2027-11-21T04:00Z")
    for e in gps.values():
        build.validate.evenement(e, set())


def test_f1_jolpica_reprend_la_main_et_panne_totale():
    fixtures = build.charger_fixtures()
    assert "Grand Prix du Portugal" not in _f1(fixtures)     # Jolpica a publié 2027 : ESPN n'est plus lu
    with pytest.raises(SourceIndisponible):                   # Jolpica en panne : la collecte précédente sera reprise
        _f1({ESPN_2027: fixtures[ESPN_2027]})


def test_sponsor_retire():
    assert sans_sponsor("Heineken São Paulo Grand Prix") == "são paulo Grand Prix"
    assert sans_sponsor("Marque Inconnue Atlantis Grand Prix") == "Marque Inconnue Atlantis Grand Prix"


# --- Natation ------------------------------------------------------------------------
def _natation(**k):
    return {e["id"]: e for e in construire(**k)["evenements"] if e["source"] == "worldaquatics"}


def _wa(fixtures, precedent=None):
    f = WorldAquatics(hors_ligne=True, fixtures=fixtures, precedent=precedent)
    f.maintenant = MAINTENANT
    return f


def _comp(ident):
    return next(c for c in build.charger_yaml("config.yaml")["competitions"] if c["id"] == ident)


def test_natation_grands_championnats_seulement():
    ev = _natation()
    assert {e["competition_id"] for e in ev.values()} == {"natation_mondiaux", "natation_mondiaux_25", "natation_europe"}
    assert ev["wa:c2"]["nom"] == "Mondiaux de natation (dates de tous les sports aquatiques)" and ev["wa:c2"]["statut"] == "a_venir"
    euros = ev["wa:c5"]  # pas de détail publié : les dates de la natation seule, sans résultat
    assert (euros["debut"][:10], euros["fin"][:10], euros["resultat"], euros["statut"]) == ("2026-08-10", "2026-08-16", None, "termine")
    assert "wa:c1" not in ev  # championnat fini : remplacé par ses courses


def test_natation_classements():
    courses = {e["nom"]: e for e in _natation().values() if e["resultat"]}
    assert set(courses) == {"200 m papillon hommes", "800 m nage libre femmes", "Relais 4 × 50 m quatre nages mixte"}
    papillon = courses["200 m papillon hommes"]
    assert papillon["ville"] == "Pékin"
    # finale, puis éliminé des séries à son rang ; ni doublon, ni disqualifié, ni série seule
    assert [(p["rang"], p["nom"]) for p in papillon["resultat"]["classement"]] == [(1, "Hugo Martel"), (2, "Ivan Kovac"), (9, "Léo Petit")]
    assert [p["ecart"] for p in papillon["resultat"]["francais"]] == ["1:46.30", "1:53.40"]
    assert [p["nom"] for p in courses["800 m nage libre femmes"]["resultat"]["podium"]] == ["Eva Novak", "Zoé Durand", "Ana Silva"]
    assert [p["nom"] for p in courses["Relais 4 × 50 m quatre nages mixte"]["resultat"]["podium"]] == ["États-Unis", "Chine", "France"]


def test_natation_rien_de_personnel_ni_de_piege():
    texte = json.dumps(list(_natation().values()), ensure_ascii=False).lower()
    assert "script" not in texte and "photo" not in texte and "secret" not in texte and '"age' not in texte


def test_natation_courses_deja_publiees_pas_relues(tmp_path):
    fixtures = build.charger_fixtures()
    comp = _comp("natation_mondiaux_25")
    premiere = _wa(fixtures).evenements(comp, None, 183)
    (tmp_path / "sports").mkdir()
    (tmp_path / "sports" / "natation.json").write_text(json.dumps({"evenements": premiere}), encoding="utf-8")
    sans_detail = {k: v for k, v in fixtures.items() if not k.startswith("worldaquatics:events/")}
    f = _wa(sans_detail, tmp_path)
    assert len(f.evenements(comp, None, 183)) == len(premiere) and f._lus == 0


def test_natation_programme_en_panne_met_la_competition_en_panne():
    """Sinon les résultats déjà publiés disparaîtraient : build.py reprend alors la collecte précédente."""
    fixtures = {k: v for k, v in build.charger_fixtures().items() if k != "worldaquatics:competitions/1/events"}
    with pytest.raises(SourceIndisponible):
        _wa(fixtures).evenements(_comp("natation_mondiaux_25"), None, 183)


def test_noms_de_courses():
    assert nom_course("Women's 4x100m Freestyle Relay", "femmes") == "Relais 4 × 100 m nage libre femmes"
    assert nom_course("Men's 1500m Freestyle", "hommes") == "1500 m nage libre hommes"
    assert nom_course(None, "hommes") is None and nom_course("Men's 4x100m Freestyle", "hommes") is None


def _natation_a_venir(fixtures, precedent=None):
    ev = construire(build.fournisseurs_par_defaut(True, fixtures, precedent))["evenements"]
    return [(e["nom"], e["source"], e["date_confirmee"]) for e in ev if e["sport"] == "natation" and e["statut"] == "a_venir"]


def test_natation_dates_de_secours_si_world_aquatics_refuse(tmp_path):
    toutes = build.charger_fixtures()
    sans = {k: v for k, v in toutes.items() if not k.startswith("worldaquatics:")}
    assert _natation_a_venir(sans) == [("Mondiaux de natation", "calendrier", False), ("Natation aux Jeux olympiques", "calendrier", False)]
    # source en ligne : pas de doublon pour Budapest ; l'autre championnat, absent de la source, reste donné par le calendrier
    budapest = "Mondiaux de natation (dates de tous les sports aquatiques)"
    attendu = [(budapest, "worldaquatics", True), ("Natation aux Jeux olympiques", "calendrier", False)]
    assert _natation_a_venir(toutes) == attendu
    # source en panne mais collecte précédente reprise : pas de doublon non plus
    (tmp_path / "sports").mkdir()
    publies = [e for e in construire()["evenements"] if e["sport"] == "natation" and e["source"] == "worldaquatics"]
    (tmp_path / "sports" / "natation.json").write_text(json.dumps({"evenements": publies}), encoding="utf-8")
    assert _natation_a_venir(sans, str(tmp_path)) == attendu
