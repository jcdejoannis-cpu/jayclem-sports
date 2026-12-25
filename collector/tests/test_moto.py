"""Moto (MotoGP, Moto2, Moto3) et motocross (MXGP, MX2, Élite) : calendriers, doublons, pilotes français."""
import build
import validate
from test_build import MAINTENANT, construire, ecrire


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
