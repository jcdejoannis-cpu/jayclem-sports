"""Moto (MotoGP, Moto2, Moto3) et motocross (MXGP, MX2, Élite) : calendriers, doublons, pilotes français."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import build
import pytest
import validate
from test_build import MAINTENANT, construire, ecrire
from test_rallye import _collecte, _course


def _par_sport(d, sport):
    return [e for e in d["evenements"] if e["sport"] == sport]


def test_un_grand_prix_donne_une_epreuve_par_categorie():
    cal = build.Calendrier()
    cal.maintenant = MAINTENANT
    config = {c["id"]: c for c in build.charger_yaml("config.yaml")["competitions"]}
    ids = set()
    for comp in ("motogp", "moto2", "moto3"):
        gp = [e for e in cal.evenements(config[comp], None, 183) if e["nom"] == "Grand Prix de France"]
        assert len(gp) == 1, comp
        validate.epreuve(gp[0])
        assert gp[0]["discipline"] == comp and gp[0]["ville"] == "Le Mans"
        ids.add(gp[0]["id"])
    assert len(ids) == 3  # identifiants distincts : pas de collision entre catégories


def test_motocross_mondial_et_championnat_de_france():
    d = construire()
    cross = _par_sport(d, "motocross")
    assert {e["discipline"] for e in cross} == {"mxgp", "mx2", "elite_mx1", "elite_mx2"}
    elite = [e for e in cross if e["categorie"] == "championnat_france"]
    assert elite and all(e["en_france"] for e in elite)
    for comp in ("mxgp", "mx2"):  # 20 Grands Prix au calendrier 2027, un seul par week-end, tous avec leur circuit
        gp = [e for e in cross if e["discipline"] == comp and e["source"] == "calendrier" and e["debut"] >= "2027"]
        assert len(gp) == len({e["debut"] for e in gp}) == 20 and all(e["ville"] for e in gp)


def test_meme_grand_prix_de_deux_sources_garde_une_seule_ligne():
    d = construire()
    le_mans = [e for e in _par_sport(d, "moto") if e["discipline"] == "motogp" and e["ville"] == "Le Mans"]
    assert len(le_mans) == 1
    assert le_mans[0]["source"] == "thesportsdb"  # la source avec l'heure exacte est gardée


def test_podium_et_pilotes_francais():
    d = construire()
    valence = next(e for e in _par_sport(d, "moto") if e["id"] == "tsdb:8001")
    assert [p["nom"] for p in valence["resultat"]["podium"]] == ["Marco Bellini", "Lucas Garnier", "Jorge Molina"]
    assert [f["rang"] for f in valence["resultat"]["francais"]] == [2, 7]
    assert not any("<" in e.get("nom", "") for e in d["evenements"])  # le Grand Prix piégé est rejeté


def test_pilotes_francais_dans_l_index(tmp_path):
    index = ecrire(construire(), tmp_path)
    ids = {e["id"] for e in index["equipes_de_france"]}
    assert {"edf-moto-m", "edf-motocross-m"} <= ids
    assert not ids & {"edf-moto-h", "edf-moto-f", "edf-motocross-h", "edf-motocross-f"}


def test_la_course_sprint_ne_remplace_pas_le_grand_prix(monkeypatch):
    from providers.thesportsdb import TheSportsDB
    f = TheSportsDB(hors_ligne=True, fixtures={})
    monkeypatch.setattr(f, "_evenements_bruts", lambda c: [
        {"idEvent": "1", "strEvent": "Italy Sprint Race", "strTimestamp": "2027-05-29T00:00:00"},
        {"idEvent": "2", "strEvent": "Italy GP", "strTimestamp": "2027-05-30T00:00:00"}])
    comp = next(c for c in build.charger_yaml("config.yaml")["competitions"] if c["id"] == "motogp")
    assert [e["nom"] for e in f.evenements(comp, None, 183)] == ["Italy GP"]


PARIS = ZoneInfo("Europe/Paris")


def _a_paris(e):
    return build._date(e["debut"]).astimezone(PARIS).strftime("%d/%m %H:%M")


@pytest.mark.parametrize("ville, motogp, moto2, moto3", [
    ("Le Mans", "16/05 15:00", "16/05 13:20", "16/05 12:00"), ("Buriram", "07/03 09:00", "07/03 07:20", "07/03 06:00"),
    ("Goiânia", "04/04 20:00", "04/04 18:20", "04/04 17:00"), ("Silverstone", "15/08 16:00", "15/08 14:20", "15/08 13:00"),
    ("Mandalika", "31/10 08:00", "31/10 06:20", "31/10 05:00"),
    # exceptions : heures Moto2 et Moto3 pas encore publiées, donc aucune heure
    ("Lusail", "14/03 18:00", None, None), ("Austin", "25/04 21:00", None, None), ("Assen", "27/06 16:00", None, None),
    ("Misano", "12/09 14:00", None, None), ("Motegi", "17/10 07:00", None, None), ("Adélaïde", "14/11 07:00", None, None)])
def test_heures_francaises_des_grands_prix(ville, motogp, moto2, moto3):
    for comp, attendu in (("motogp", motogp), ("moto2", moto2), ("moto3", moto3)):
        gp = [e for e in _collecte(comp, []) if e["ville"] == ville]
        assert len(gp) == 1
        assert (None if gp[0]["debut"].endswith("T00:00:00Z") else _a_paris(gp[0])) == attendu, comp


def test_les_22_grands_prix_ont_une_heure_et_un_fuseau_valides():
    gps = [x for x in build.Calendrier().entrees if "motogp" in (x.get("competitions") or [])]
    assert len(gps) == 22
    for x in gps:
        assert x["heures"].get("motogp") and set(x["heures"]) <= set(x["competitions"]) and ZoneInfo(x["fuseau"]), x["nom"]
        for h in x["heures"].values():
            assert datetime.strptime(h, "%H:%M").strftime("%H:%M") == h, x["nom"]


def _le_mans(course, maintenant=MAINTENANT):
    return next(e for e in _collecte("motogp", [course], maintenant) if e["id"] == "tsdb:1")


def test_heure_posee_seulement_si_la_source_n_en_a_pas():
    assert _le_mans(_course("1", "France GP", "2027-05-16"))["debut"] == "2027-05-16T13:00:00Z"
    assert _le_mans(_course("1", "France GP", "2027-05-16", "12:30:00"))["debut"] == "2027-05-16T12:30:00Z"  # changement de dernière minute
    assert _le_mans(_course("1", "France GP", "2027-05-15"))["debut"] == "2027-05-15T00:00:00Z"  # autre jour : notre heure ne vaut plus
    assert _le_mans(_course("1", "France GP", "2027-11-21"))["debut"] == "2027-11-21T00:00:00Z"


@pytest.mark.parametrize("quand, statut", [((16, 8), "a_venir"), ((16, 14), "en_cours"), ((17, 8), "termine")])
def test_statut_selon_l_heure_du_depart(quand, statut):
    maintenant = datetime(2027, 5, *quand, tzinfo=timezone.utc)
    assert _le_mans(_course("1", "France GP", "2027-05-16"), maintenant)["statut"] == statut
    calendrier = [e for e in _collecte("motogp", [], maintenant) if e["ville"] == "Le Mans"]
    assert [e["statut"] for e in calendrier] == [statut]


def test_grand_prix_annule_reste_annule():
    e = _le_mans({**_course("1", "France GP", "2027-05-16"), "strStatus": "Cancelled"})
    assert (e["statut"], e["debut"]) == ("annule", "2027-05-16T13:00:00Z")
