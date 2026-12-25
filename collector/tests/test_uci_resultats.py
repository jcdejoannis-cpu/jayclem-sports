"""Cyclocross, route et VTT : calendrier et résultats des sources officielles de l'UCI (fausses données de fixtures/uci_resultats.json)."""
from datetime import datetime, timezone

import yaml

import build
import validate
from providers.uci_resultats import _MONDIAUX_ROUTE, UCIResultats, dates_calendrier, jour_local, nom_et_ville

MAINTENANT = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
CONFIG = yaml.safe_load((build.ICI / "config.yaml").read_text(encoding="utf-8"))
COMPETITIONS = {c["id"]: c for c in CONFIG["competitions"]}


def lecteur():
    f = UCIResultats(hors_ligne=True, fixtures=build.charger_fixtures())
    f.maintenant = MAINTENANT
    return f


def epreuves(comp_id, f=None):
    return (f or lecteur()).evenements(COMPETITIONS[comp_id], None, 183)


def test_config_cyclocross():
    for cid in ("cyclocross_cdm", "cyclocross_mondiaux", "cyclocross_europe", "cyclocross_france"):
        c = COMPETITIONS[cid]
        assert c["source"] == "uci" and c["discipline"] == "cyclocross" and c["uci"]["discipline"] == 3


def test_dates_et_noms():
    assert dates_calendrier("19 Dec 2026") == ("2026-12-19T00:00:00Z", None)
    assert dates_calendrier("29 Jan - 31 Jan 2027") == ("2027-01-29T00:00:00Z", "2027-01-31T00:00:00Z")
    assert dates_calendrier("30 Dec - 02 Jan 2027") == ("2026-12-30T00:00:00Z", "2027-01-02T00:00:00Z")
    assert dates_calendrier("n'importe quoi") is None and dates_calendrier("31 Feb 2027") is None
    assert jour_local(datetime(2026, 11, 26, 23, tzinfo=timezone.utc)) == "2026-11-27T00:00:00Z"
    assert nom_et_ville("2026-2027 UCI Cyclo-cross World Cup #4, Antwerpen", "X", None) == ("Manche 4 – Antwerpen", "Antwerpen")
    assert nom_et_ville("2027 UCI Cyclo-cross World Championships", "Mondiaux", "Hippodrome, Ville") == ("Mondiaux", "Hippodrome")


def test_coupe_du_monde_resultats_et_a_venir():
    sortie = epreuves("cyclocross_cdm")
    par_id = {e["id"]: e for e in sortie}
    # Courses terminées : une épreuve par catégorie connue (le relais mixte est ignoré).
    assert set(par_id) == {"uci:r700001", "uci:r700002", "uci:c950002"}
    elite = par_id["uci:r700001"]
    assert elite["nom"] == "Manche 1 – Villefictive · Élite hommes" and elite["genre"] == "hommes"
    assert elite["debut"] == "2026-11-27T00:00:00Z" and elite["statut"] == "termine"
    r = elite["resultat"]
    assert len(r["classement"]) == 30 and r["classement"][0]["nom"] == "Marc Essai"
    assert [p["rang"] for p in r["podium"]] == [1, 2, 3]
    assert [(p["rang"], p["nom"]) for p in r["francais"]] == [(2, "Jules Fictif"), (33, "Léo Invente")]
    assert par_id["uci:r700002"]["nom"].endswith("Juniors femmes") and par_id["uci:r700002"]["genre"] == "femmes"
    # La manche 1 est aussi dans le calendrier : gardée une seule fois. La manche 2 est à venir, sans genre précis.
    a_venir = par_id["uci:c950002"]
    assert a_venir["statut"] == "a_venir" and a_venir["genre"] == "mixte" and a_venir["resultat"] is None
    assert a_venir["nom"] == "Manche 2 – Futureville" and a_venir["debut"] == "2027-01-10T00:00:00Z"
    for e in sortie:
        validate.evenement(e)


def test_aucun_champ_interdit():
    texte = str(epreuves("cyclocross_cdm"))
    for interdit in ("BirthDate", "2000", "Age", "EQUIPE FICTIVE", "Bib", "FICTIF\"", "DNF", "Abandon"):
        assert interdit not in texte


def test_mondiaux_france_et_europe():
    f = lecteur()
    mondiaux = epreuves("cyclocross_mondiaux", f)
    assert [(e["debut"], e["fin"], e["ville"]) for e in mondiaux] == [
        ("2027-01-30T14:10:00Z", None, "Hippodrome Fictif"), ("2027-01-31T14:10:00Z", None, "Hippodrome Fictif")]  # heures : calendriers/cyclocross.yaml
    france = epreuves("cyclocross_france", f)
    assert len(france) == 1 and france[0]["pays"] == "FRA" and france[0]["categorie"] == "championnat_france"
    # Europe : seuls les championnats d'Europe (pas les panaméricains) ; le nom piégé fait rejeter la course.
    europe = epreuves("cyclocross_europe", f)
    assert [e["id"] for e in europe] == ["uci:r700004"]
    try:
        validate.evenement(europe[0])
        assert False, "le nom « <SCRIPT> » aurait dû être rejeté"
    except validate.DonneeInvalide:
        pass


def test_resultat_classement_borne():
    lignes = [{"rang": i, "nom": f"Nom {i}", "nation": "NED"} for i in range(1, 32)]
    try:
        validate.resultat({"podium": lignes[:3], "classement": lignes, "francais": []})
        assert False, "31 lignes : trop"
    except validate.DonneeInvalide:
        pass
    propre = validate.resultat({"podium": lignes[:3], "classement": lignes[:30], "francais": [], "autre": "jeté"})
    assert set(propre) == {"podium", "classement", "francais", "leader"} and len(propre["classement"]) == 30


def test_source_en_panne():
    f = UCIResultats(hors_ligne=True, fixtures={})
    f.maintenant = MAINTENANT
    try:
        f.evenements(COMPETITIONS["cyclocross_cdm"], None, 183)
        assert False, "sans aucune source, la panne doit être signalée"
    except Exception as exc:  # SourceIndisponible
        assert "uci" in str(exc)


def test_autres_competitions_ignorees():
    assert lecteur().evenements(COMPETITIONS["cyclisme_worldtour"], None, 183) == []  # pas de bloc uci


def test_route_grands_tours_classiques_et_mondiaux():
    f = lecteur()
    tours = {e["id"]: e for e in epreuves("grands_tours", f)}
    # Seul le classement final est gardé (pas les étapes) ; le Tour 2025 est hors de la fenêtre de 6 mois.
    assert {i for i in tours if ":r" in i} == {"uci:r710101", "uci:r710201"}
    tdf = tours["uci:r710101"]
    assert tdf["nom"] == "Tour de France" and tdf["sport"] == "cyclisme_route" and tdf["genre"] == "hommes"
    assert (tdf["debut"], tdf["fin"]) == ("2026-07-04T00:00:00Z", "2026-07-26T00:00:00Z")
    assert tdf["resultat"]["podium"][0]["nom"] == "Tadej Champion" and len(tdf["resultat"]["classement"]) == 30
    assert [x["nom"] for x in tdf["resultat"]["francais"]] == ["Paul Francais"]  # l'abandon n'est pas classé
    assert tours["uci:r710201"]["nom"] == "Tour de France Femmes · Élite femmes"
    # Monuments : Il Lombardia oui, l'Amstel Gold Race (World Tour, pas un Monument) non.
    assert [(e["id"], e["nom"]) for e in epreuves("monuments", f) if e["statut"] == "termine"] == [("uci:r710301", "Tour de Lombardie")]
    noms = sorted(e["nom"] for e in epreuves("cyclisme_mondiaux", f) if e["statut"] == "termine")
    assert noms == ["Mondiaux de cyclisme sur route · contre-la-montre · Juniors hommes",
                    "Mondiaux de cyclisme sur route · contre-la-montre · Élite hommes",
                    "Mondiaux de cyclisme sur route · course en ligne · Élite hommes"]  # relais mixte ignoré


def test_route_a_venir_calendrier_officiel():
    f = lecteur()
    def a_venir(comp):
        return [(e["nom"], e["genre"], e["debut"][:10], (e["fin"] or "")[:10], e["ville"]) for e in epreuves(comp, f) if e["statut"] == "a_venir"]
    assert a_venir("monuments") == [  # espoirs et « À travers la Flandre » écartés, une ligne par genre
        ("Milan-San Remo · Élite femmes", "femmes", "2027-03-20", "", "Sanremo"), ("Milan-San Remo", "hommes", "2027-03-20", "", "Sanremo"),
        ("Tour des Flandres", "hommes", "2027-04-04", "", "Audenarde"), ("Paris-Roubaix", "hommes", "2027-04-11", "", "Roubaix"),
        ("Liège-Bastogne-Liège", "hommes", "2027-04-25", "", "Liège")]
    assert a_venir("grands_tours") == [
        ("Tour d'Italie", "hommes", "2027-05-08", "2027-05-30", None), ("Tour d'Italie · Élite femmes", "femmes", "2027-05-29", "2027-06-06", None),
        ("Tour de France", "hommes", "2027-07-02", "2027-07-25", None), ("Tour d'Espagne", "hommes", "2027-09-04", "2027-09-26", None)]
    assert a_venir("cyclisme_mondiaux") == [("Mondiaux de cyclisme sur route", "mixte", "2027-08-24", "2027-09-05", "Haute-Savoie")]
    assert _MONDIAUX_ROUTE.search("2028 UCI Road World Championships") and not _MONDIAUX_ROUTE.search("2027 UCI Para-cycling Road World Championships")


def test_route_en_panne_ou_piegee():
    """Calendrier, page de détail ou lien douteux : la source est déclarée en panne, et la publication précédente est reprise."""
    import copy
    import pytest
    from providers.base import SourceIndisponible
    propres = build.charger_fixtures()
    def essai(modifier):
        fx = copy.deepcopy(propres)
        modifier(fx)
        f = UCIResultats(hors_ligne=True, fixtures=fx)
        f.maintenant = MAINTENANT
        with pytest.raises(SourceIndisponible):
            f.evenements(COMPETITIONS["monuments"], None, 183)
    essai(lambda fx: fx.pop("uci:calendrier-ROA"))
    essai(lambda fx: fx.update({"uci:/competition-details/2027/ROA/970002": "<html>rien</html>"}))
    def lien_piege(fx):
        fx["uci:calendrier-ROA"]["items"][0]["items"][0]["items"][0]["detailsLink"]["url"] = "//ailleurs.example/competition-details/2027/ROA/970001"
    essai(lien_piege)


def test_vtt_cross_country_seulement():
    f = lecteur()
    cdm = {e["id"]: e for e in epreuves("vtt_cdm", f)}
    # XCO et XCC gardés, descente (DHI), manche « DHI » seule et marathon ignorés ; manche de mai 2027 à venir.
    assert set(cdm) == {"uci:r720101", "uci:r720102", "uci:c960001"}
    assert cdm["uci:r720101"]["discipline"] == "xco" and cdm["uci:r720102"]["discipline"] == "xcc"
    assert cdm["uci:r720101"]["nom"] == "Coupe du monde de VTT · XCO · Élite hommes"
    assert cdm["uci:r720101"]["ville"] == "Les Gets" and cdm["uci:r720101"]["sport"] == "vtt"
    assert cdm["uci:c960001"]["statut"] == "a_venir" and cdm["uci:c960001"]["ville"] == "Nove Mesto na Morave"
    mondiaux = {e["id"]: e for e in epreuves("vtt_mondiaux", f)}
    assert set(mondiaux) == {"uci:r720301", "uci:c960004"}  # éliminateur (XCE) ignoré
    try:  # nom piégé « <SCRIPT> » : la course entière est rejetée par la validation
        validate.evenement(mondiaux["uci:r720301"])
        assert False, "« <SCRIPT> » aurait dû être rejeté"
    except validate.DonneeInvalide:
        pass
    texte = str(cdm)
    for interdit in ("BirthDate", "Bib", "EQUIPE FICTIVE", "Age"):
        assert interdit not in texte


def test_resultats_deja_publies_repris(tmp_path):
    import json
    (tmp_path / "sports").mkdir()
    ancien = {"podium": [{"rang": 1, "nom": "Déjà Publié", "nation": "FRA"}], "classement": [], "francais": [],
              "leader": None}
    (tmp_path / "sports" / "cyclisme.json").write_text(json.dumps({"evenements": [
        {"id": "uci:r710301", "resultat": ancien}]}), encoding="utf-8")
    f = UCIResultats(hors_ligne=True, fixtures=build.charger_fixtures(), precedent=tmp_path)
    f.maintenant = MAINTENANT
    lombardie = epreuves("monuments", f)[0]
    assert lombardie["resultat"] == ancien  # course finie : pas relue
