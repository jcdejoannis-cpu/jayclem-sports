"""Rallye WRC et noms français des sports mécaniques : nos calendriers habillent les courses de TheSportsDB."""
from datetime import datetime, timezone

import build
import pytest
import validate
from providers.thesportsdb import TheSportsDB
from test_build import MAINTENANT, construire

CONFIG = {c["id"]: c for c in build.charger_yaml("config.yaml")["competitions"]}
JANVIER = datetime(2027, 1, 22, 9, 0, tzinfo=timezone.utc)


def _collecte(comp: str, evenements: list[dict], maintenant=MAINTENANT, podiums: dict | None = None) -> list[dict]:
    """Collecte d'une seule compétition : TheSportsDB (réponses fictives), puis nos calendriers."""
    ligue = CONFIG[comp]["thesportsdb_id"]
    fixtures = {f"eventsnextleague.php?id={ligue}": {"events": evenements}}
    fixtures |= {f"eventresults.php?id={i}": {"results": r} for i, r in (podiums or {}).items()}
    config = {**build.charger_yaml("config.yaml"), "competitions": [CONFIG[comp]]}
    return build.construire([TheSportsDB(hors_ligne=True, fixtures=fixtures), build.Calendrier()], config, [], {}, maintenant)["evenements"]


def _course(ident, nom, jour, heure="00:00:00", pays=None):
    return {"idEvent": ident, "strEvent": nom, "dateEvent": jour, "strTime": heure, "strCountry": pays}


def test_les_quinze_rallyes_avec_leurs_jours_et_leur_ville():
    rallyes = [e for e in construire()["evenements"] if e["sport"] == "rallye" and e["debut"] >= "2027"]
    assert len(rallyes) == 15 and all(e["ville"] and e["pays"] and e["nom"].startswith(("Rallye", "Safari")) for e in rallyes)
    for e in rallyes:  # du jeudi au dimanche
        assert build._date(e["debut"]).weekday() == 3 and (build._date(e["fin"]) - build._date(e["debut"])).days == 3, e["nom"]
    monte_carlo = rallyes[0]
    assert (monte_carlo["nom"], monte_carlo["ville"], monte_carlo["en_france"]) == ("Rallye Monte-Carlo", "Gap", True)
    assert (monte_carlo["debut"][:10], monte_carlo["fin"][:10]) == ("2027-01-21", "2027-01-24")
    assert monte_carlo["id"] == "tsdb:7101"  # l'identifiant de la source est gardé : « Mon programme » le retrouve


def test_speciales_essais_et_sprints_ecartes():
    noms = ["WRC Rallye Monte-Carlo SS14", "WRC Rallye Monte-Carlo Shakedown", "WRC Rallye Monte-Carlo "]
    rallyes = _collecte("wrc", [_course(str(i), n, "2027-01-24", pays="Monaco") for i, n in enumerate(noms)], JANVIER)
    assert [e["id"] for e in rallyes if e["source"] == "thesportsdb"] == ["tsdb:2"]
    assert len([e for e in rallyes if e["nom"] == "Rallye Monte-Carlo"]) == 1
    seances = ["Thailand Practice", "Thailand Free Practice 2", "Thailand Qualifying 1", "Thailand Sprint Race", "Buriram Test 1"]
    motos = _collecte("motogp", [_course(str(i), n, "2027-03-07") for i, n in enumerate([*seances, "Thailand GP"])])
    assert [e["id"] for e in motos if e["source"] == "thesportsdb"] == ["tsdb:5"]


@pytest.mark.parametrize("maintenant, statut", [(MAINTENANT, "a_venir"), (JANVIER, "en_cours"),
                                                (datetime(2027, 1, 25, 9, 0, tzinfo=timezone.utc), "termine")])
def test_un_rallye_dure_quatre_jours(maintenant, statut):
    e = next(e for e in _collecte("wrc", [_course("1", "WRC Rallye Monte-Carlo", "2027-01-24")], maintenant) if e["id"] == "tsdb:1")
    assert e["statut"] == statut


def test_rallye_annule_reste_annule():
    annule = {**_course("1", "Rally Saudi Arabia", "2027-11-28"), "strStatus": "Cancelled"}
    e = next(e for e in _collecte("wrc", [annule]) if e["id"] == "tsdb:1")
    assert (e["nom"], e["statut"], e["date_confirmee"]) == ("Rallye d'Arabie saoudite", "annule", False)


@pytest.mark.parametrize("comp, nom", [("motogp", "Thailand GP"), ("moto2", "Thailand Grand Prix Moto2"), ("moto3", "PTT Grand Prix")])
def test_meme_nom_et_meme_ville_pour_les_trois_categories(comp, nom):
    e = next(e for e in _collecte(comp, [_course("1", nom, "2027-03-07", "08:00:00")]) if e["id"] == "tsdb:1")
    assert (e["nom"], e["ville"], e["pays"]) == ("Grand Prix de Thaïlande", "Buriram", "THA")
    assert e["debut"] == "2027-03-07T08:00:00Z" and e["fin"] is None  # l'heure de la source est gardée


def test_autre_saison_nom_francais_mais_pas_la_ville():
    podium = [{"intPosition": str(i), "strPlayer": f"Pilote {i}", "strCountry": "Spain"} for i in (1, 2, 3)]
    e = next(e for e in _collecte("moto3", [_course("1", "Motorrad Grand Prix von Österreich Moto3", "2026-09-20")], podiums={"1": podium})
             if e["id"] == "tsdb:1")
    assert (e["nom"], e["ville"], e["pays"]) == ("Grand Prix d'Autriche", None, "AUT")
    assert e["statut"] == "termine" and len(e["resultat"]["podium"]) == 3


def test_grand_prix_deplace_une_seule_ligne():
    """La source annonce une nouvelle date : la course garde son nom français et notre ancienne date disparaît."""
    qatar = [e for e in _collecte("motogp", [_course("1", "Qatar GP", "2027-11-21")]) if e["nom"] == "Grand Prix du Qatar"]
    assert [e["debut"][:10] for e in qatar] == ["2027-11-21"]


def test_un_nom_piege_est_rejete_avant_d_etre_habille():
    assert not any(e["id"] == "tsdb:1" for e in _collecte("motogp", [_course("1", "Thailand GP <script>alert(1)</script>", "2027-03-07")]))


def test_chaque_course_mecanique_a_ses_mots_cles():
    for x in build.Calendrier().entrees:
        comps = set(x.get("competitions") or [x["competition_id"]])
        if comps & {"wrc", "motogp", "mxgp"}:
            assert x.get("alias") and validate.sans_accents(" ".join(x["alias"])) == " ".join(x["alias"]), x["nom"]
