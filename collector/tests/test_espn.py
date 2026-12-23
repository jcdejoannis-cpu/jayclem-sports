"""ESPN : source de secours complète (foot, rugby), noms ramenés à ceux de TheSportsDB, piège rejeté, panne sans dégât."""
import logging

import build
from providers.base import SourceIndisponible
from providers.espn import ESPN, nom_equipe, statut_depuis
from providers.football_data import FootballData
from providers.thesportsdb import TheSportsDB
from test_build import MAINTENANT, construire, ecrire


def _de(d, comp):
    return [m for m in d["matchs"] if m["competition_id"] == comp]


def test_top14_vient_d_espn(caplog):
    with caplog.at_level(logging.INFO, logger="collecteur"):
        d = construire()
    matchs = _de(d, "top14")
    assert matchs and {m["source"] for m in matchs} == {"espn"}
    assert "/top14 sauté" in caplog.text  # les sources suivantes (dont TheSportsDB) ne sont plus sollicitées : moins de refus 429
    joues = [m for m in matchs if m["statut"] == "termine"]
    assert joues and all(m["score_domicile"] is not None for m in joues)
    assert all(m["score_domicile"] is None for m in matchs if m["statut"] == "a_venir")


def test_premiere_division_seulement():
    """Étape 15 : plus de Ligue 2, d'Arkema ni de Pro D2 ; les coupes ne gardent que les matchs d'un club de première division."""
    d = construire()
    assert not {m["competition_id"] for m in d["matchs"]} & {"ligue2", "premiere_ligue", "pro_d2", "elite1"}
    paires = lambda comp: {(m["domicile"], m["exterieur"]) for m in _de(d, comp)}
    assert paires("ligue_des_champions") == {("Paris Saint-Germain", "Real Madrid"), ("Arsenal", "Monaco")}   # pas Bayern - Inter
    assert paires("coupe_de_france") == {("Lyon", "US Concarneau"), ("Olympique Imaginaire", "Marseille")}   # pas les deux amateurs
    assert paires("champions_cup") == {("Section Paloise", "Leinster")}                                    # pas Leinster - Munster


def test_clubs_de_reference_introuvables_met_la_source_en_panne():
    fixtures = {k: v for k, v in build.charger_fixtures().items() if k != "espn:soccer/fra.1"}
    d = construire([ESPN(hors_ligne=True, fixtures=fixtures)])
    assert not _de(d, "coupe_de_france") and not _de(d, "ligue_des_champions")   # sans clubs de référence : rien n'est publié
    assert any(s["source"] == "espn/coupe_de_france" and not s["ok"] for s in d["sources"])


def test_clubs_de_reference_de_la_saison_en_cours_seulement():
    """L'année civile 2026 contient la fin de 2025-26 : un club relégué (Nantes) n'est plus un club de Ligue 1."""
    def match(annee, dom, ext):
        return {"season": {"year": annee}, "competitions": [{"competitors": [
            {"homeAway": "home", "team": {"displayName": dom}}, {"homeAway": "away", "team": {"displayName": ext}}]}]}
    f = ESPN(hors_ligne=True, fixtures={"espn:soccer/fra.1": {"events": [
        match(2025, "Nantes", "Lille"), match(2026, "Lille", "Lens")]}})
    assert f._clubs("soccer/fra.1", 30) == {"Lille", "Lens"}


def test_classement_ligue1_depuis_espn_meme_si_football_data_fournit_les_matchs():
    d = construire()
    tableau = d["classements"]["ligue1"]["tableaux"][0]["lignes"]
    assert [l["nom"] for l in tableau] == ["Paris Saint-Germain", "Marseille", "Monaco"]      # trié par rang, noms habituels
    assert tableau[0]["points"] == 35 and tableau[0]["equipe"] == "11 V · 2 N · 1 D"
    assert d["classements"]["ligue1"]["saison"] == "2026-27"


def test_classement_d_une_ancienne_saison_ignore():
    f = ESPN(hors_ligne=True, fixtures={"espn:soccer/fra.1:classement": {"children": [{"standings": {
        "seasonDisplayName": "2022-23 French Ligue 1", "entries": [{"team": {"displayName": "Lille"}, "stats": [
            {"name": "rank", "value": 1}, {"name": "points", "value": 80}]}]}}]}})
    f.maintenant = MAINTENANT
    assert f.classements({"id": "ligue1", "sport": "foot", "espn": "soccer/fra.1"}) is None
    assert f.classements({"id": "top14", "sport": "rugby", "espn": "rugby/270559"}) is None   # rugby : ESPN ne donne qu'une saison ancienne


def test_noms_ramenes_aux_noms_habituels():
    assert nom_equipe("rugby", {"displayName": "Bordeaux Begles"}) == "Union Bordeaux Bègles"
    assert nom_equipe("rugby", {"displayName": "Lyon"}) == "Lyon OU"      # au rugby, « Lyon » est le LOU
    assert nom_equipe("foot", {"displayName": "Lyon"}) == "Lyon"          # au foot, l'OL garde son nom
    assert nom_equipe("foot", {"displayName": "Stade Rennais"}) == "Rennes"
    assert nom_equipe("foot", {"displayName": "Nouveau Club"}) == "Nouveau Club"
    assert nom_equipe("foot", "pas un objet") is None


def test_pas_d_equipe_en_double(tmp_path):
    index = ecrire(construire(), tmp_path)
    for sport in ("foot", "rugby"):
        noms = [(e["nom"], e["genre"]) for e in index["equipes"] if e["sport"] == sport]  # OM et OM féminin : deux équipes
        assert len(noms) == len(set(noms))
    rugby = {e["nom"] for e in index["equipes"] if e["sport"] == "rugby"}
    assert "Union Bordeaux Bègles" in rugby and "Bordeaux Begles" not in rugby and "Pau" not in rugby


def test_statuts():
    def ev(nom, etat, fini=False):
        return {"status": {"type": {"name": nom, "state": etat, "completed": fini}}}
    assert statut_depuis(ev("STATUS_FULL_TIME", "post", True)) == "termine"
    assert statut_depuis(ev("STATUS_SCHEDULED", "pre")) == "a_venir"
    assert statut_depuis(ev("STATUS_TBD", "pre")) == "a_venir"
    assert statut_depuis(ev("STATUS_FIRST_HALF", "in")) == "en_cours"
    assert statut_depuis(ev("STATUS_POSTPONED", "post")) == "reporte"
    assert statut_depuis(ev("STATUS_CANCELED", "post")) == "annule"
    assert statut_depuis({"status": "bizarre"}) == "a_venir"


def test_piege_rejete_et_amicaux_france_seulement():
    d = construire()
    assert not any("<" in (m["domicile"] + m["exterieur"]) for m in d["matchs"])
    amicaux = _de(d, "foot_amicaux")
    assert amicaux and all("France" in (m["domicile"], m["exterieur"]) for m in amicaux)
    assert not any("Germany" in (m["domicile"], m["exterieur"]) for m in d["matchs"])


def test_espn_en_panne_ne_bloque_pas_football_data():
    class EnPanne(ESPN):
        def evenements(self, *a, **k):
            raise SourceIndisponible("espn : panne simulée")

    fixtures = build.charger_fixtures()
    d = construire([FootballData(hors_ligne=True, fixtures=fixtures), EnPanne(hors_ligne=True), TheSportsDB(hors_ligne=True, fixtures=fixtures)])
    assert _de(d, "ligue1") and any(not s["ok"] for s in d["sources"])
    assert {m["source"] for m in _de(d, "top14")} == {"thesportsdb"}   # le Top 14 est repris par TheSportsDB


def test_annees_demandees():
    f = ESPN()
    f.maintenant = MAINTENANT                      # décembre 2026 : résultats depuis juin 2026, puis 2027
    assert f._annees(183) == [2026, 2027]
    f.maintenant = MAINTENANT.replace(month=3)     # mars 2026 : il faut aussi la fin de 2025
    assert f._annees(183) == [2025, 2026, 2027]
