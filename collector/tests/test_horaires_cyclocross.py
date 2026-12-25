"""Heures de départ du cyclocross : tableau de l'UCI (Coupe du monde) et calendriers/cyclocross.yaml (France, Mondiaux)."""
import json
from datetime import datetime, timezone

import build
import pytest
import validate
from providers.uci_resultats import CATEGORIES, UCIResultats, lire_horaires, nom_et_ville

CONFIG = {c["id"]: c for c in build.charger_yaml("config.yaml")["competitions"]}
LIEN = "/competition-hub/2026-2027-uci-cyclo-cross-world-cup/3Abcdefghijkl"
PLAN = f"<loc>https://www.uci.org/competition-hub/2025-2026-uci-cyclo-cross-world-cup/9Zzzzzzzzzzz</loc><loc>https://www.uci.org{LIEN}</loc>"


def _manche(ville, pays, jour, departs):
    lignes = "".join(f"<span>{j}</span><span>{h}</span><span>{c} <b>LIVE</b></span>" for j, h, c in departs)
    return f"<!-- Round --><div><b>{ville} <i>({pays})</i></b>\n<span>{jour}</span>{lignes}</div>"


def _page(*manches):
    """Comme sur le site : du HTML dans du JSON dans un attribut."""
    dedans = json.dumps({"html": "".join(manches)}).replace("<", "\\u003C").replace(">", "\\u003E")
    return "<div data-props=\"" + json.dumps({"c": dedans}).replace('"', "&quot;") + "\"></div>"


GAVERE = _manche("Gavere", "BEL", "Sat 26 Dec 2026", [("Fri 25 Dec", "18:15", "Women Junior"), ("Sat 26 Dec", "13:40", "Women Elite"),
                                                    ("Sat 26 Dec", "15:10", "Men Elite")])


def _entree(numero, nom, dates, pays="BEL", lieu="Gavere"):
    return {"name": nom, "colourCode": "cyclo-cross", "venue": lieu, "country": pays, "dates": dates,
            "detailsLink": {"url": f"/competition-details/2027/CRO/{numero}"}}


def _lecteur(maintenant, *entrees, races=None, page=_page(GAVERE), precedent=None):
    fixtures = {"uci:calendrier-CRO": {"items": [{"items": [{"items": list(entrees)}]}]}, "uci:plan-du-site": PLAN, "uci:" + LIEN: page}
    if page is None:
        del fixtures["uci:" + LIEN]
    f = UCIResultats(hors_ligne=True, fixtures=fixtures, precedent=precedent)
    f.maintenant = maintenant
    f._saisons_utiles = lambda *_: [1] if races else []
    if races:
        f._competitions_saison = lambda *_: [{"CompetitionId": 5, "CompetitionName": entrees[0]["name"], "ClassCode": "CDM",
                                              "CountryIsoCode3": "BEL", "StartDate": races[0]["StartDate"]}]
        fixtures["uci:races-5"] = {"data": races}
        f._classement = lambda *_: None
    return f


MANCHE_6 = _entree(79209, "2026-2027 UCI Cyclo-cross World Cup #6, Gavere", "26 Dec 2026")


def _epreuves(f, comp="cyclocross_cdm"):
    sortie = f.evenements(CONFIG[comp], None, 183)
    return {e["id"]: validate.evenement(e) for e in sortie}


def test_tableau_de_l_uci():
    glasgow = _manche("Glasgow Scotland", "GBR", "Sun 13 Dec 2026", [("Sun 13 Dec", "12:40", "Women Elite")])
    zonhoven = _manche("Zonhoven", "BEL", "Sun 3 Jan 2027", [("Sun 3 Jan", "15:10", "Men Elite"), ("Sun 28 Feb", "10:00", "Men Junior")])
    ailleurs = _manche("Tokyo", "JPN", "Sat 9 Jan 2027", [("Sat 9 Jan", "13:00", "Men Elite")])
    assert lire_horaires(_page(GAVERE, glasgow, zonhoven, ailleurs)) == {
        ("2026-12-25", "Women Junior"): "2026-12-25T17:15:00Z", ("2026-12-26", "Women Elite"): "2026-12-26T12:40:00Z",
        ("2026-12-26", "Men Elite"): "2026-12-26T14:10:00Z",
        ("2026-12-13", "Women Elite"): "2026-12-13T12:40:00Z",   # heure de Londres
        ("2027-01-03", "Men Elite"): "2027-01-03T14:10:00Z",     # date incohérente et fuseau inconnu : ignorés
    }
    assert lire_horaires("<html>rien</html>") == {} and lire_horaires(_page(_manche("X", "BEL", "Sat 26 Dec 2026", [("Sat 26 Dec", "25:99", "Men Elite")]))) == {}


def test_manche_a_venir_une_ligne_par_course_elite():
    e = _epreuves(_lecteur(datetime(2026, 12, 25, 20, tzinfo=timezone.utc), MANCHE_6))
    assert {i: (x["nom"], x["genre"], x["debut"], x["statut"]) for i, x in e.items()} == {
        "uci:c79209-f": ("Manche 6 – Gavere · Élite femmes", "femmes", "2026-12-26T12:40:00Z", "a_venir"),
        "uci:c79209": ("Manche 6 – Gavere · Élite hommes", "hommes", "2026-12-26T14:10:00Z", "a_venir")}


@pytest.mark.parametrize("heure, femmes, hommes", [(9, "a_venir", "a_venir"), (13, "en_cours", "a_venir"), (15, "en_cours", "en_cours")])
def test_le_jour_de_la_course(heure, femmes, hommes):
    """L'UCI ouvre la compétition dans ses résultats dès minuit, parfois avec une partie des courses : aucune ne disparaît ni ne double."""
    maintenant = datetime(2026, 12, 26, heure, tzinfo=timezone.utc)
    minuit = f"/Date({int(datetime(2026, 12, 25, 23, tzinfo=timezone.utc).timestamp() * 1000)})/"
    courses = [{"Id": 901, "CategoryCode": "Women Elite", "StartDate": minuit}]
    e = _epreuves(_lecteur(maintenant, MANCHE_6, races=courses))
    assert {i: (x["debut"][11:16], x["statut"]) for i, x in e.items()} == {"uci:r901": ("12:40", femmes), "uci:c79209": ("14:10", hommes)}
    e = _epreuves(_lecteur(maintenant, MANCHE_6, races=[*courses, {"Id": 902, "CategoryCode": "Men Elite", "StartDate": minuit}]))
    assert set(e) == {"uci:r901", "uci:r902"}


def test_sans_tableau_la_manche_reste_affichee_sans_heure():
    e = _epreuves(_lecteur(datetime(2026, 12, 25, 20, tzinfo=timezone.utc), MANCHE_6, page=None))
    assert [(x["id"], x["genre"], x["debut"]) for x in e.values()] == [("uci:c79209", "mixte", "2026-12-26T00:00:00Z")]


def test_page_en_panne_les_heures_deja_publiees_sont_gardees(tmp_path):
    maintenant = datetime(2026, 12, 25, 20, tzinfo=timezone.utc)
    publies = list(_epreuves(_lecteur(maintenant, MANCHE_6)).values())
    (tmp_path / "sports").mkdir()
    (tmp_path / "sports" / "cyclocross.json").write_text(json.dumps({"evenements": publies}), encoding="utf-8")
    e = _epreuves(_lecteur(maintenant, MANCHE_6, page=None, precedent=str(tmp_path)))
    assert {i: x["debut"] for i, x in e.items()} == {x["id"]: x["debut"] for x in publies}


def test_france_et_mondiaux_a_l_heure_francaise():
    f = _lecteur(datetime(2026, 12, 25, 20, tzinfo=timezone.utc),
                 _entree(79295, "Championnats de France de cyclo-cross", "09 Jan - 10 Jan 2027", "FRA", "Quelneuc"),
                 _entree(74371, "2027 UCI Cyclo-cross World Championships", "29 Jan - 31 Jan 2027", "BEL", "Wellington Racecourse"))
    france, mondiaux = _epreuves(f, "cyclocross_france"), _epreuves(f, "cyclocross_mondiaux")
    assert [(e["debut"], e["fin"]) for e in france.values()] == [("2027-01-10T13:25:00Z", None), ("2027-01-10T14:50:00Z", None)]
    assert [(e["debut"], e["ville"]) for e in mondiaux.values()] == [("2027-01-30T14:10:00Z", "Ostende"), ("2027-01-31T14:10:00Z", "Ostende")]


def test_fichier_a_la_main():
    for h in build.charger_yaml("calendriers/cyclocross.yaml")["horaires"]:
        assert h["competition_id"] in CONFIG and h["categorie"] in CATEGORIES and datetime.fromisoformat(f"{h['jour']}T{h['heure']}")
    assert nom_et_ville("2027 UCI Cyclo-cross World Championships", "Mondiaux", "Wellington Racecourse") == ("Mondiaux", "Ostende")
