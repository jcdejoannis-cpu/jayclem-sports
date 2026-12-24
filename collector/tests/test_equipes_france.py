"""Équipes de France : repérage dans les matchs, noms en français, analyses séparées par sport et genre."""
import analyse
import build
from providers import pays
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
