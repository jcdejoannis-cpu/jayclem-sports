"""Hockey : site officiel de la FFHG (fausses données de fixtures/ffhg.json, pièges fabriqués ici)."""
import copy
from datetime import datetime, timezone

import pytest
import yaml

import build
import validate
from providers.base import SourceIndisponible
from providers.ffhg import FFHG, heure_paris

MAINTENANT = datetime(2026, 12, 18, 12, tzinfo=timezone.utc)
CONFIG = yaml.safe_load((build.ICI / "config.yaml").read_text(encoding="utf-8"))
COMPETITIONS = {c["id"]: c for c in CONFIG["competitions"]}


def lecteur(fixtures=None):
    f = FFHG(hors_ligne=True, fixtures=fixtures if fixtures is not None else build.charger_fixtures())
    f.maintenant = MAINTENANT
    return f


def matchs(f=None, comp="magnus"):
    return (f or lecteur()).evenements(COMPETITIONS[comp], None, 183)


def test_config_hockey():
    for cid, type_ffhg in (("magnus", 1), ("coupe_france_hockey", 5), ("d1_hockey", 2), ("elite_f_hockey", 8)):
        assert COMPETITIONS[cid]["sport"] == "hockey" and COMPETITIONS[cid]["ffhg"]["type"] == type_ffhg
    assert COMPETITIONS["elite_f_hockey"]["genre"] == "femmes"


def test_heure_paris():
    assert heure_paris("2026-09-15 20:00") == "2026-09-15T18:00:00Z"   # heure d'été
    assert heure_paris("2026-12-19 20:30") == "2026-12-19T19:30:00Z"   # heure d'hiver
    assert heure_paris("demain soir") is None and heure_paris(None) is None


def test_matchs_magnus():
    ms = matchs()
    assert len(ms) == 9  # l'entrée « Non assigné » est ignorée
    for m in ms:
        validate.match(m)  # chaque match passe la validation
    par_id = {m["id"]: m for m in ms}
    joue = par_id["ffhg:390"]
    assert joue["domicile"] == "Pionniers de Chamonix Mont-Blanc"  # nom déjà utilisé dans l'appli : suivis gardés
    assert (joue["statut"], joue["score_domicile"], joue["score_exterieur"]) == ("termine", 2, 4)
    a_venir = par_id["ffhg:400"]
    assert a_venir["statut"] == "a_venir" and a_venir["score_domicile"] is None
    assert a_venir["debut"] == "2026-12-19T19:30:00Z" and a_venir["lieu"] == "Gap - Alp'Arena"
    # rien d'autre que les champs du format commun (pas de logo ni d'identifiant FFHG d'équipe)
    assert set(joue) == set(validate.match(joue))


def test_saison_precedente_seulement_avant_novembre():
    f = lecteur()
    assert [s["id"] for s in f._saisons(1)] == [240]
    f.maintenant = datetime(2026, 9, 20, tzinfo=timezone.utc)
    assert [s["id"] for s in f._saisons(1)] == [220, 240]


def test_classement():
    f = lecteur()
    matchs(f)
    c = validate.classement(f.classements(COMPETITIONS["magnus"]))
    assert c["saison"] == "2026-2027"
    lignes = c["tableaux"][0]["lignes"]
    assert [l["nom"] for l in lignes] == ["Dragons de Rouen", "Rapaces de Gap", "Pionniers de Chamonix Mont-Blanc"]
    assert lignes[1]["points"] == 41 and lignes[1]["equipe"] == "14 V · 9 D"


def _pieges():
    fx = copy.deepcopy(build.charger_fixtures())
    ren = fx["ffhg:get_rencontres-240-714-1000"]["data"]["data"]
    ren[0]["receveur"]["libelle_complet"] = "<script>alert(1)</script>"
    ren[1]["etat"] = "T"
    ren[1]["score"] = [{"equipe_id": "x", "score": "beaucoup"}]          # terminé sans score lisible
    ren[2]["date_rencontre"] = "19/12/2026"                              # format inconnu
    ren[3]["receveur"]["libelle_complet"] = "GOTHIQUES D'AMIENS"        # majuscules
    ren[3]["receveur"]["id"] = 103
    ren[3]["score"][0]["equipe_id"] = 103
    ren[4]["etat"] = "E"
    ren[4]["score"] = [{"equipe_id": 366, "score": 1}, {"equipe_id": 400, "score": 0}]
    ren[5]["etat"] = "R"
    return fx, ren


def test_pieges():
    fx, ren = _pieges()
    f = lecteur(fx)
    ms = {m["id"]: m for m in matchs(f)}
    assert "ffhg:380" not in ms and "ffhg:391" not in ms  # terminé sans score, date illisible : ignorés
    with pytest.raises(validate.DonneeInvalide):
        validate.match(ms["ffhg:370"])  # le nom piégé est refusé par la validation
    assert ms["ffhg:390"]["domicile"] == "Gothiques d'Amiens"  # nom soigné déjà vu dans un autre match
    assert (ms["ffhg:400"]["statut"], ms["ffhg:400"]["score_domicile"]) == ("en_cours", 1)
    assert ms["ffhg:401"]["statut"] == "reporte"


def test_reponse_inattendue():
    fx = copy.deepcopy(build.charger_fixtures())
    fx["ffhg:get_competition_by_type-1"] = {"success": False}
    with pytest.raises(SourceIndisponible):
        matchs(lecteur(fx))
    fx["ffhg:get_competition_by_type-1"] = {"success": True, "data": {"data": []}}
    with pytest.raises(SourceIndisponible):
        matchs(lecteur(fx))


def test_competition_sans_bloc_ffhg():
    assert lecteur().evenements({"id": "x", "nom": "X", "sport": "hockey"}, None, 183) == []


def _ffhg(phases, reponses):
    f = FFHG(hors_ligne=True, fixtures={f"ffhg:get_classementsphase-{i}": {"success": True, "data": {"data": r}} for i, r in reponses.items()})
    f._phases["elite_f_hockey"] = phases
    return f


def _positions(*noms):
    return {"positions": [{"position": i, "equipe": {"nom_court": n}, "nombre_point": 9 - i, "nombre_victoire": 3, "nombre_defaite": 1} for i, n in enumerate(noms, 1)]}


def test_classement_deux_phases_et_phase_a_deux_poules():
    phases = [(1, "Élite A", "2026-2027"), (2, "Élite B", "2026-2027")]
    f = _ffhg(phases, {1: [_positions("TOU", "GAP"), _positions("LYON")], 2: _positions("BREST")})
    c = validate.classement(f.classements({"id": "elite_f_hockey"}))
    assert [(t["titre"], [l["nom"] for l in t["lignes"]]) for t in c["tableaux"]] == [
        ("Élite A, poule 1", ["Tou", "Gap"]), ("Élite A, poule 2", ["Lyon"]), ("Élite B", ["Brest"])]
    # Une phase suivante entre les mêmes équipes passe devant ; la saison d'avant n'est jamais mélangée.
    f = _ffhg([(9, "Ancienne", "2025-2026"), (1, "Saison régulière", "2026-2027"), (2, "Maintien", "2026-2027")],
              {9: _positions("NICE"), 1: _positions("GAP", "LYON"), 2: _positions("GAP")})
    assert [t["titre"] for t in f.classements({"id": "elite_f_hockey"})["tableaux"]] == ["Maintien", "Saison régulière"]


def test_classement_en_panne_signale():
    import pytest
    from providers.base import SourceIndisponible
    with pytest.raises(SourceIndisponible):   # le dernier classement publié sera repris
        _ffhg([(1, "Élite A", "2026-2027")], {}).classements({"id": "elite_f_hockey"})


def test_nom_abrege_dans_les_matchs():
    assert FFHG(hors_ligne=True)._nom({"id": 1595, "libelle_court": "TOU"}) == "Tours"   # « TOURS » dans le classement
