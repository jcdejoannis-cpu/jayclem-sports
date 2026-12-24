"""Ski alpin et nordique : calendrier et résultats de la FIS (fausses pages de fixtures/fis.json)."""
import json
from datetime import datetime, timezone

import pytest
import yaml

import build
import validate
from providers.base import SourceIndisponible
from providers.fis_resultats import FISResultats, date_course, discipline_et_nom, lignes_resultats, saisons

MAINTENANT = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
CONFIG = yaml.safe_load((build.ICI / "config.yaml").read_text(encoding="utf-8"))
COMPETITIONS = {c["id"]: c for c in CONFIG["competitions"]}


def lecteur(**kw):
    f = FISResultats(hors_ligne=True, fixtures=build.charger_fixtures(), **kw)
    f.maintenant = MAINTENANT
    return f


def epreuves(comp_id, f=None):
    return {e["id"]: e for e in (f or lecteur()).evenements(COMPETITIONS[comp_id], None, 183)}


def test_config_ski():
    sports = {COMPETITIONS[c]["sport"] for c in ("ski_alpin_cdm", "ski_alpin_mondiaux")}
    assert sports == {"ski_alpin"}
    assert {COMPETITIONS[c]["sport"] for c in ("fond_cdm", "saut_cdm", "combine_cdm", "nordique_mondiaux")} == {"ski_nordique"}
    assert {COMPETITIONS[c]["sport"] for c in ("biathlon_cdm", "biathlon_mondiaux")} == {"biathlon"}


def test_saisons():
    assert saisons(MAINTENANT) == [2027]
    assert saisons(datetime(2026, 5, 1, tzinfo=timezone.utc)) == [2025, 2026]
    assert saisons(datetime(2026, 9, 1, tzinfo=timezone.utc)) == [2026, 2027]


def test_disciplines():
    assert discipline_et_nom("AL", "Giant Slalom") == ("geant", "Géant")
    assert discipline_et_nom("AL", "Slalom") == ("slalom", "Slalom")
    assert discipline_et_nom("AL", "Training") is None
    assert discipline_et_nom("CC", "10km Mass Start Free") == ("fond", "10 km départ groupé libre")
    assert discipline_et_nom("NK", "Individual Gundersen Normal Hill/10km") == (
        "combine_nordique", "Combiné nordique, Gundersen tremplin normal/10 km")


def test_coupe_du_monde_alpin():
    par_id = epreuves("ski_alpin_cdm")
    # L'entraînement (catégorie TRA) n'est pas une course ; la course annulée reste, sans résultat.
    assert set(par_id) == {"fis:900101", "fis:900102", "fis:900201", "fis:900202", "fis:900203", "fis:900204", "fis:900205"}
    geant = par_id["fis:900101"]
    assert geant["nom"] == "Géant femmes" and geant["genre"] == "femmes" and geant["discipline"] == "geant"
    assert geant["sport"] == "ski_alpin" and geant["ville"] == "Soelden" and geant["pays"] == "AUT"
    assert geant["debut"] == "2026-10-24T08:00:00Z" and geant["statut"] == "termine"
    r = geant["resultat"]
    assert r["podium"][0]["nom"] == "Anna Siegerin" and len(r["classement"]) == 30
    assert [(x["rang"], x["nom"]) for x in r["francais"]] == [(2, "Romane Mirande"), (33, "Lea Fictive")]
    assert par_id["fis:900102"]["statut"] == "annule" and par_id["fis:900102"]["resultat"] is None
    assert par_id["fis:900202"]["statut"] == "a_venir" and par_id["fis:900202"]["discipline"] == "descente"
    assert par_id["fis:900201"]["ville"] == "Val d'Isere"  # « &#39; » décodé


def test_jury_et_champs_prives_jamais_lus():
    texte = str(epreuves("ski_alpin_cdm"))
    for interdit in ("JURY", "Personne", "1999", "6531", "Abandon", "ABANDON"):
        assert interdit not in texte


def test_nom_piege_rejete():
    super_g = epreuves("ski_alpin_cdm")["fis:900203"]
    try:
        validate.evenement(super_g)
        assert False, "« <script> » aurait dû être rejeté"
    except validate.DonneeInvalide:
        pass


def test_nordique_fond_et_saut():
    fond = epreuves("fond_cdm")["fis:900401"]
    assert fond["nom"] == "10 km départ individuel classique hommes" and fond["discipline"] == "fond"
    assert fond["sport"] == "ski_nordique" and fond["resultat"]["francais"][0]["nom"] == "Richard Jouve"
    saut = epreuves("saut_cdm")["fis:900501"]
    assert saut["nom"].startswith("Saut, grand tremplin") and saut["resultat"]["podium"][0]["ecart"] == "299.5 pts"
    assert epreuves("combine_cdm") == {} and epreuves("nordique_mondiaux") == {}
    validate.evenement(fond)
    validate.evenement(saut)


def test_mondiaux_a_venir():
    mondiaux = epreuves("ski_alpin_mondiaux")
    assert list(mondiaux) == ["fis:900301"] and mondiaux["fis:900301"]["statut"] == "a_venir"
    assert mondiaux["fis:900301"]["categorie"] == "mondiaux"


def test_resultats_deja_publies_repris(tmp_path):
    (tmp_path / "sports").mkdir()
    ancien = {"podium": [{"rang": 1, "nom": "Déjà Publié", "nation": "FRA"}], "classement": [], "francais": [],
              "leader": None}
    (tmp_path / "sports" / "ski.json").write_text(json.dumps({"evenements": [
        {"id": "fis:900101", "resultat": ancien}, {"id": "autre:1", "resultat": {"x": 1}}]}), encoding="utf-8")
    f = lecteur(precedent=tmp_path)
    assert epreuves("ski_alpin_cdm", f)["fis:900101"]["resultat"] == ancien
    assert f._lus == 2  # seules les deux autres courses finies ont été lues


def test_source_en_panne_et_reglage_invalide():
    f = FISResultats(hors_ligne=True, fixtures={})
    f.maintenant = MAINTENANT
    for comp in (COMPETITIONS["ski_alpin_cdm"], {**COMPETITIONS["ski_alpin_cdm"], "fis": {"secteurs": ["XX"], "categorie": "WC"}}):
        try:
            f.evenements(comp, None, 183)
            assert False, "une panne ou un réglage invalide doit être signalé"
        except SourceIndisponible:
            pass
    assert f.evenements(COMPETITIONS["f1"], None, 183) == []


def test_lignes_sans_tableau():
    assert lignes_resultats("<html>aucun tableau</html>") == []


def test_courses_sans_heure():
    """La FIS publie souvent le jour avant l'heure : la course est gardée, sans heure (Tournée des Quatre Tremplins)."""
    saut = epreuves("saut_cdm")
    assert set(saut) == {"fis:900501", "fis:900503", "fis:900504"}  # ni la qualification, ni le total de la tournée
    femmes = validate.evenement(saut["fis:900503"])
    assert femmes["debut"] == "2026-12-28T00:00:00Z" and femmes["statut"] == "a_venir" and femmes["ville"] == "Oberstdorf"


def test_tour_de_ski():
    fond = epreuves("fond_cdm")
    assert set(fond) == {"fis:900401", "fis:900402", "fis:900404"}
    assert fond["fis:900402"]["nom"] == "Tour de Ski, 1.3 km sprint classique femmes"
    assert fond["fis:900402"]["debut"] == "2027-01-01T00:00:00Z"  # « 02:15 » : faute de frappe de la FIS, heure ignorée
    assert fond["fis:900404"]["debut"] == "2027-01-03T14:30:00Z"


def test_date_course():
    assert date_course('data-date="2027-13-45" data-iso-date=""') is None
    assert date_course('data-date="<script>" data-iso-date="demain"') is None
    assert date_course('data-iso-date="2027-02-30T10:00:00+01:00"') is None
    assert date_course('data-date="2027-01-10"').isoformat() == "2027-01-10T00:00:00+00:00"


def test_deux_slaloms_la_meme_saison_sont_publies():
    """Défaut du 24/12/2026 : « Slalom femmes » de Courchevel et de Flachau comptaient pour une seule course."""
    d = build.construire([lecteur()], {**CONFIG, "competitions": [COMPETITIONS[c] for c in ("ski_alpin_cdm", "saut_cdm", "fond_cdm")]}, [], {}, MAINTENANT)
    ids = {e["id"] for e in d["evenements"]}
    assert {"fis:900204", "fis:900205", "fis:900503", "fis:900504", "fis:900402", "fis:900404"} <= ids and len(ids) == len(d["evenements"])


def test_course_annulee_marque_actuelle():
    """Tremblant, 5 décembre 2026 : la page écrit « status__item_cancelled », pas « selected »."""
    f = lecteur()
    cle = next(k for k in f.fixtures if "event-details" in k and "eventid=99001" in k)
    page = f.fixtures[cle]
    assert 'status__item_selected" title="Cancelled"' in page
    f.fixtures = {**f.fixtures, cle: page.replace('status__item_selected" title="Cancelled"', 'status__item_cancelled"\n  title="Cancelled"')}
    par_id = epreuves("ski_alpin_cdm", f)
    assert par_id["fis:900102"]["statut"] == "annule" and par_id["fis:900101"]["statut"] == "termine"


def _equipe(classe, rang, nom, nation, valeurs="", equipiers=("FICTIVE Camille", "INVENTÉ Paul")):
    """Une nation et ses équipiers, écrits comme sur les pages de la FIS."""
    ligne = (f'<a class="table-row table-row_theme_main m-0" href="#"><div class="g-row container"><div class="g-lg-1 justify-right bold pr-1">{rang}</div>'
             f'<div class="g-lg-1 gray"><span class="bib bib_red">2</span></div><div class="g-lg-2 justify-right gray pr-1">3505793</div>'
             f'<div class="{classe} justify-left bold">\n {nom} </div><div class="g-lg-1 justify-left"></div>'
             f'<span class="country__name-short">{nation}</span>{valeurs}</div></a>')
    return ligne + "".join(
        f'<a class="table-row table-row_theme_additional bt" href="#"><div class="g-lg-1 justify-right pr-1 gray bold"></div><div class="gray">2-{i}</div>'
        f'<div class="justify-left bold"><div class="g-xs-24 justify-left athlete-name">{n} </div></div><div class="justify-left">1999</div>'
        f'<div class="justify-right blue bold">1:42.11</div></a>' for i, n in enumerate(equipiers, 1))


def _page(*lignes):
    return '<a class="table-row" href="#">menu</a><div id="events-info-results" class="table__body"><div class="g-xs-24 bold">Final</div>' + "".join(lignes) + "</div>"


def test_courses_par_equipes():
    """Défaut du 24/12/2026 : les courses par équipes (une ligne par nation, puis ses équipiers) n'avaient aucun classement."""
    bleu, noir = '<div class="justify-right blue bold">{}</div>', '<div class="justify-right bold">{}</div>'
    fond = lignes_resultats(_page(_equipe("g-lg-14", 1, "SWEDEN 1", "SWE", bleu.format("18:11.10")),
                                  _equipe("g-lg-14", 2, "FRANCE 2", "FRA", bleu.format("18:15.56") + noir.format("+4.46")),
                                  _equipe("g-lg-14", 3, "FRANCE 1", "FRA"), _equipe("g-lg-14", "", "GREAT BRITAIN", "GBR")))
    assert [(l["rang"], l["nom"], l["nation"], l["ecart"]) for l in fond] == [
        (1, "Suède 1", "SWE", "18:11.10"), (2, "France 2", "FRA", "+4.46"), (3, "France 1", "FRA", None)]  # abandon : pas de place
    saut = lignes_resultats(_page(_equipe("g-lg", 1, "NORWAY", "NOR", bleu.format("1012.4")), _equipe("g-lg", 2, "P.R. CHINA", "CHN", bleu.format("256.3"))), points=True)
    assert [(l["nom"], l["ecart"]) for l in saut] == [("Norvège", "1012.4 pts"), ("Chine", "256.3 pts")]
    combine = lignes_resultats(_page(_equipe("g-lg-8", 1, "NORWAY", "NOR", '<div class="justify-right">427.9</div>' + bleu.format("40:04.5"))))
    assert combine[0]["ecart"] == "40:04.5"
    alpin = lignes_resultats(_page(_equipe("g-lg-8", 1, "UNITED STATES OF AMERICA 1", "USA", noir.format(" 2:40.89 "))))
    assert (alpin[0]["nom"], alpin[0]["ecart"]) == ("États-Unis 1", "2:40.89")
    texte = json.dumps([fond, saut, combine, alpin], ensure_ascii=False)
    assert not any(x in texte for x in ("FICTIVE", "Fictive", "1999", "3505793"))  # ni équipier, ni année, ni code FIS


def test_equipe_au_nom_piege_rejetee():
    lignes = lignes_resultats(_page(_equipe("g-lg-8", 1, "&lt;img src=x&gt; 1", "SWE")))
    with pytest.raises(validate.DonneeInvalide):
        validate.resultat({"podium": lignes, "classement": lignes, "francais": [], "leader": None})
