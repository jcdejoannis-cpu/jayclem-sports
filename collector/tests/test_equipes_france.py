"""Équipes de France : repérage dans les matchs, noms en français, analyses séparées par sport et genre."""
import json
from collections import Counter
from datetime import datetime, timezone

import analyse
import build
from providers import pays
from providers.espn import ESPN
from providers.ihf import IHF
from providers.thesportsdb import TheSportsDB
from test_build import construire, ecrire


def test_est_france():
    for nom in ("France", "France Women", "Équipe de France", "XV de France", "france-xv"):
        assert build.est_france(nom), nom
    for nom in ("Stade Français", "France U21", "Paris FC", "Francs Borains"):
        assert not build.est_france(nom), nom


def test_noms_des_selections_en_francais():
    assert pays.nom_selection("Netherlands") == "Pays-Bas"
    assert pays.nom_selection("Spain Women") == "Espagne"
    assert pays.nom_selection("Wales") == "Pays de Galles"
    noms = {"SWEDEN 1": "Suède 1", "UNITED STATES OF AMERICA  2": "États-Unis 2", "P.R. CHINA": "Chine", "Bulgaria": "Bulgarie", "France": "France", "FIS 1": "FIS 1"}
    assert {n: pays.nom_equipe_nationale(n) for n in noms} == noms  # inconnu : gardé tel quel
    assert all(pays.est_nation(n) for n in ("Suède 1", "Norway", "Kazakhstan 2", "FRA")) and not any(pays.est_nation(n) for n in ("Camille Roussel", None, ""))
    assert pays.nom_selection("Olympique Lyonnais") == "Olympique Lyonnais"  # un club n'est pas traduit


def test_matchs_des_bleus_et_des_bleues_marques():
    d = construire()
    edf = {(m["domicile"], m["exterieur"]): m["edf"] for m in d["matchs"] if m.get("edf")}
    assert edf[("France", "Pays-Bas")] == "edf-foot-h"
    assert edf[("France", "Espagne")] == "edf-foot-f"   # « France Women » / « Spain Women »
    assert edf[("France", "Irlande")] == "edf-rugby-h"
    assert not any(m.get("edf") for m in d["matchs"] if "France" not in (m["domicile"], m["exterieur"]))


def test_index_liste_les_equipes_de_france(tmp_path):
    index = ecrire(construire(), tmp_path)
    ids = {e["id"]: e for e in index["equipes_de_france"]}
    assert {"edf-foot-h", "edf-foot-f", "edf-rugby-h", "edf-biathlon-f", "edf-f1-m"} <= set(ids)
    assert "edf-f1-h" not in ids  # sport automobile : « pilotes français », sans genre
    assert ids["edf-foot-h"]["nombre"] == 4  # dont le match amical France-Brésil venu d'ESPN
    assert ids["edf-biathlon-f"]["nombre"] > 0  # sport individuel : toutes les courses femmes
    assert not any(e["nom"] == "France" for e in index["equipes"])  # pas en double avec les clubs


def test_analyse_separee_par_sport_et_genre():
    def m(sport, genre, dom, ext, sd, se, jour):
        return {"id": f"{sport}{jour}", "sport": sport, "genre": genre, "statut": "termine", "domicile": dom,
                "exterieur": ext, "score_domicile": sd, "score_exterieur": se, "debut": f"2026-11-{jour:02d}T20:00:00Z"}
    res = analyse.analyser([m("foot", "hommes", "France", "Italie", 2, 0, 1),
                            m("rugby", "hommes", "France", "Irlande", 10, 30, 2),
                            m("foot", "femmes", "France", "Espagne", 1, 1, 3)])
    par = {(a["sport"], a["genre"]): a for a in res if a["equipe"] == "France"}
    assert par[("foot", "hommes")]["forme"] == ["V"]
    assert par[("rugby", "hommes")]["forme"] == ["D"]
    assert "points marqués" in par[("rugby", "hommes")]["phrase"]
    assert par[("foot", "femmes")]["forme"] == ["N"]


CONFIG = {c["id"]: c for c in build.charger_yaml("config.yaml")["competitions"]}
NOEL = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)


def _collecte(ids, *sources):
    config = {**build.charger_yaml("config.yaml"), "competitions": [CONFIG[i] for i in ids]}
    return build.construire([*sources, build.Calendrier()], config, [], {}, NOEL)["evenements"]


def _hand(ident, jour, domicile, exterieur, score=(None, None), statut="FT", suffixe=" Handball Women"):
    return {"idEvent": ident, "strTimestamp": f"{jour}T17:00:00", "strHomeTeam": domicile + suffixe, "strAwayTeam": exterieur + suffixe,
            "intHomeScore": score[0], "intAwayScore": score[1], "strStatus": statut}


def test_les_quatre_grandes_competitions_de_hand_sont_suivies():
    """Oubli signalé par le propriétaire le 25/12/2026 : l'Euro féminin gagné par la France n'était pas dans l'appli."""
    assert {(CONFIG[i]["sport"], CONFIG[i]["genre"]) for i in ("mondial_hand", "euro_hand", "mondial_hand_f", "euro_hand_f")} == {("hand", "hommes"), ("hand", "femmes")}
    for genre in ("hommes", "femmes"):  # chaque sport d'équipe a au moins une compétition internationale par genre (hockey féminin : novembre 2027)
        internationales = {c["sport"] for c in CONFIG.values() if c["genre"] == genre and c.get("type") != "epreuve"
                           and c["id"].startswith(("mondial", "euro_", "coupe_monde", "six_nations", "nations_league", "wxv"))}
        assert internationales >= {"foot", "hand", "rugby"}


def test_euro_lu_tour_par_tour_jusqu_a_la_finale():
    """La liste d'une saison s'arrête à 15 matchs : la finale n'y est pas, elle est dans son tour."""
    fixtures = {
        "eventsround.php?id=4893&r=1&s=2026": {"events": [_hand("1", "2026-12-05", "France", "Poland", ("30", "17")),
                                                          _hand("2", "2026-12-03", "Turkey", "Greece", ("24", "22"))]},
        "eventsround.php?id=4893&r=150&s=2026": {"events": [_hand("3", "2026-12-18", "Norway", "France", ("32", "33"), "NS")]},
        "eventsround.php?id=4893&r=200&s=2026": {"events": [_hand("4", "2026-12-20", "France", "Germany", ("28", "18"))]},
    }
    matchs = _collecte(["euro_hand_f"], TheSportsDB(hors_ligne=True, fixtures=fixtures))
    assert [(m["domicile"], m["score_domicile"], m["score_exterieur"], m["exterieur"], m["statut"], m["edf"]) for m in matchs] == [
        ("France", 30, 17, "Pologne", "termine", "edf-hand-f"), ("Norvège", 32, 33, "France", "termine", "edf-hand-f"),
        ("France", 28, 18, "Allemagne", "termine", "edf-hand-f")]


def test_annee_sans_euro_une_seule_question(monkeypatch):
    demandes = []
    monkeypatch.setattr(TheSportsDB, "_get", lambda self, page, params: demandes.append((page, params.get("r"), params.get("s"))) or {"events": None})
    _collecte(["euro_hand_f"], TheSportsDB(hors_ligne=True))
    assert [d for d in demandes if d[0] == "eventsround.php"] == [("eventsround.php", "1", "2026"), ("eventsround.php", "1", "2027")]


def test_dates_provisoires_ecartees():
    """Mondial de hockey : avant le programme officiel, la source met tous les matchs à la même heure."""
    def lot(*jours):
        return {"events": [_hand(str(i), j, "France", a, statut="NS", suffixe=" Ice Hockey") for i, (j, a) in enumerate(zip(jours, ("Lithuania", "Italy", "Poland")))]}
    provisoire = _collecte(["mondial_hockey_d1"], TheSportsDB(hors_ligne=True, fixtures={"eventsseason.php?id=5467&s=2027": lot(*["2027-05-01"] * 3)}))
    officiel = _collecte(["mondial_hockey_d1"], TheSportsDB(hors_ligne=True, fixtures={"eventsseason.php?id=5467&s=2027": lot("2027-05-01", "2027-05-02", "2027-05-04")}))
    assert provisoire == [] and [m["exterieur"] for m in officiel] == ["Lituanie", "Italie", "Pologne"]


def test_coupe_du_monde_de_foot_matchs_des_bleus_seulement():
    def match(ident, dom, ext, scores):
        return {"id": ident, "date": "2026-07-09T20:00Z", "status": {"type": {"state": "post", "completed": True}},
                "competitions": [{"competitors": [{"homeAway": c, "team": {"displayName": n}, "score": s} for c, n, s in zip(("home", "away"), (dom, ext), scores)]}]}
    fixtures = {"espn:soccer/fifa.world": {"events": [match("1", "France", "Morocco", ("2", "0")), match("2", "Spain", "Belgium", ("1", "0"))]}}
    matchs = _collecte(["coupe_monde_foot"], ESPN(hors_ligne=True, fixtures=fixtures))
    assert [(m["domicile"], m["score_domicile"], m["score_exterieur"], m["exterieur"], m["edf"]) for m in matchs] == [("France", 2, 0, "Maroc", "edf-foot-h")]


def test_matchs_saisis_a_la_main():
    """Un match à la main est toujours un match de la France, dans une compétition connue, avec un score complet s'il est passé."""
    saisis = build.Calendrier().matchs
    for m in saisis:
        assert "France" in (m["domicile"], m["exterieur"]) and m["domicile"] != m["exterieur"] and CONFIG[m["competition_id"]], m
        assert m.get("score") is None or [type(x) for x in m["score"]] == [int, int], m
        assert datetime.fromisoformat(m["debut"])
    matchs = _collecte(sorted({m["competition_id"] for m in saisis}))
    assert len(matchs) == len(saisis) == len({m["id"] for m in matchs})
    for m in matchs:  # terminé avec un score, à venir sans score
        assert (m["statut"] == "termine") == (m["score_domicile"] is not None) == (m["debut"][:10] < NOEL.date().isoformat()), m
    assert Counter(m["edf"] for m in matchs) == {"edf-rugby-h": 7, "edf-rugby-f": 11, "edf-hand-h": 6, "edf-hand-f": 1}
    fidji = next(m for m in matchs if m["exterieur"] == "Fidji")
    assert (fidji["score_domicile"], fidji["score_exterieur"], fidji["debut"]) == (54, 17, "2026-11-07T00:00:00Z")  # score juste, jour seul


def test_match_a_la_main_remplace_par_la_source():
    """Tournoi féminin 2027 : quand la source publie un match déjà saisi à la main, il n'apparaît qu'une fois, avec son heure."""
    lot = {"events": [_hand("9", "2027-04-10", "Italy", "France", statut="NS", suffixe=" Women")]}
    matchs = _collecte(["six_nations_f"], TheSportsDB(hors_ligne=True, fixtures={"eventsseason.php?id=5563&s=2027": lot}))
    assert [(m["debut"], m["domicile"], m["exterieur"]) for m in matchs if m["debut"] < "2027-04-12"] == [("2027-04-10T17:00:00Z", "Italie", "France")]
    assert len(matchs) == 5


def test_mondial_de_hand_secours_si_le_site_officiel_est_muet():
    """Le nom de ligue écrit dans config.yaml n'existait pas chez TheSportsDB : le secours était en panne sans bruit."""
    decembre = datetime(2027, 12, 21, 12, tzinfo=timezone.utc)
    fixtures = {"eventsround.php?id=4896&r=1&s=2027": {"events": [_hand("1", "2027-12-01", "France", "Tunisia", ("43", "18")), _hand("2", "2027-12-01", "Spain", "Cuba", ("30", "20"))]},
                "eventsround.php?id=4896&r=125&s=2027": {"events": [_hand("3", "2027-12-15", "Denmark", "France", ("26", "31"))]},
                "eventsround.php?id=4896&r=200&s=2027": {"events": [_hand("4", "2027-12-19", "France", "Norway", ("27", "26"))]}}
    config = {**build.charger_yaml("config.yaml"), "competitions": [CONFIG["mondial_hand_f"]]}
    muet = IHF(hors_ligne=True, fixtures={})  # page introuvable
    d = build.construire([muet, TheSportsDB(hors_ligne=True, fixtures=fixtures)], config, [], {}, decembre)
    assert [(m["domicile"], m["exterieur"], m["edf"]) for m in d["evenements"]] == [
        ("France", "Tunisie", "edf-hand-f"), ("Danemark", "France", "edf-hand-f"), ("France", "Norvège", "edf-hand-f")]


def test_mondial_de_hand_site_officiel_present_secours_inutile(monkeypatch):
    demandes = []
    monkeypatch.setattr(TheSportsDB, "_get", lambda self, page, params: demandes.append(page) or {})
    config = {**build.charger_yaml("config.yaml"), "competitions": [CONFIG["mondial_hand"]]}
    d = build.construire([IHF(hors_ligne=True, fixtures=build.charger_fixtures()), TheSportsDB(hors_ligne=True)], config, [], {}, NOEL)
    assert d["evenements"] and {m["source"] for m in d["evenements"]} == {"ihf"} and demandes == []


def test_competitions_internationales_ont_un_numero_de_ligue():
    """La recherche par nom ne marche pas pour l'international (liste coupée à 5 ligues) : sans numéro, la source est en panne."""
    sans = [c["id"] for c in CONFIG.values() if c.get("thesportsdb_nom") and c.get("thesportsdb_pays", "France") is None and not c.get("thesportsdb_id") and not c.get("espn")]
    assert sans == []  # celles d'ESPN ont déjà une source complète


def test_amicaux_et_qualifications_a_part_de_l_euro(monkeypatch):
    """Même ligue chez la source pour l'Euro et ses qualifications (tour 0) : deux compétitions chez nous, sans doublon."""
    fixtures = {"eventsround.php?id=4894&r=0&s=2027": {"events": [_hand("1", "2027-03-14", "France", "Poland", statut="NS", suffixe=" Handball")]},
                "eventsround.php?id=4894&r=1&s=2027": {"events": [_hand("2", "2027-01-14", "France", "Spain", ("30", "29"), suffixe=" Handball")]},
                "eventsround.php?id=5484&r=0&s=2026": {"events": [_hand("3", "2026-11-28", "Germany", "France", ("34", "34")), _hand("4", "2026-11-28", "Austria", "Spain", ("20", "24"))]}}
    demandes, vrai = [], TheSportsDB._get
    monkeypatch.setattr(TheSportsDB, "_get", lambda self, page, params: (demandes.append(page), vrai(self, page, params))[1])
    source = TheSportsDB(hors_ligne=True, fixtures=fixtures)
    par_comp = {i: _collecte([i], source) for i in ("euro_hand", "euro_hand_qualif", "hand_amicaux_f")}
    assert set(demandes) == {"eventsround.php"}  # listes générales coupées à 15 matchs : plus demandées
    assert [m["exterieur"] for m in par_comp["euro_hand"]] == ["Espagne"]
    pologne = [m for m in par_comp["euro_hand_qualif"] if m["exterieur"] == "Pologne"]
    assert [m["id"] for m in pologne] == ["tsdb:1"] and len(par_comp["euro_hand_qualif"]) == 4  # la saisie à la main s'efface
    assert [(m["domicile"], m["score_domicile"], m["score_exterieur"], m["edf"]) for m in par_comp["hand_amicaux_f"] if m["statut"] == "termine"] == [
        ("Allemagne", 34, 34, "edf-hand-f")]


def test_amicaux_relus_meme_si_le_dernier_est_ancien(monkeypatch, tmp_path):
    """La règle « tournoi fini » ne doit pas arrêter une compétition étalée sur l'année."""
    (tmp_path / "sports").mkdir()
    ancien = {"id": "tsdb:9", "type": "match", "competition_id": "hand_amicaux_f", "statut": "termine", "debut": "2026-09-26T18:00:00Z"}
    (tmp_path / "sports" / "hand.json").write_text(json.dumps({"evenements": [ancien]}))
    demandes = []
    monkeypatch.setattr(TheSportsDB, "_get", lambda self, page, params: demandes.append(params["s"]) or {"events": None})
    _collecte(["hand_amicaux_f"], TheSportsDB(hors_ligne=True, precedent=tmp_path))
    assert demandes == ["2026", "2027"]


def test_adversaire_pas_encore_connu():
    """« Hongrie ou Tunisie » : visible comme match, jamais comme équipe à suivre, et remplacé quand la source donne le vrai adversaire."""
    seul = _collecte(["hand_amicaux"])
    assert [m["exterieur"] for m in seul] == ["Grèce", "Hongrie ou Tunisie"]
    assert [e["nom"] for e in build.equipes_connues(seul)] == ["Grèce"]
    assert set(build.matchs_par_equipe(seul)) == {"edf-hand-h", "hand:grece"}
    lot = {"events": [_hand("7", "2027-01-10", "France", "Hungary", statut="NS", suffixe=" Handball")]}
    avec = _collecte(["hand_amicaux"], TheSportsDB(hors_ligne=True, fixtures={"eventsround.php?id=5483&r=0&s=2027": lot}))
    assert [m["exterieur"] for m in avec] == ["Grèce", "Hongrie"]
