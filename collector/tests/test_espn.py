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


def test_ligue2_et_top14_viennent_d_espn(caplog):
    with caplog.at_level(logging.INFO, logger="collecteur"):
        d = construire()
    for comp in ("ligue2", "top14"):
        matchs = _de(d, comp)
        assert matchs and {m["source"] for m in matchs} == {"espn"}
        assert f"/{comp} sauté" in caplog.text  # les sources suivantes (dont TheSportsDB) ne sont plus sollicitées : moins de refus 429
    joues = [m for m in _de(d, "ligue2") if m["statut"] == "termine"]
    assert joues and all(m["score_domicile"] is not None for m in joues)
    assert all(m["score_domicile"] is None for m in _de(d, "ligue2") if m["statut"] == "a_venir")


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


def test_espn_en_panne_thesportsdb_reprend():
    class EnPanne(ESPN):
        def evenements(self, *a, **k):
            raise SourceIndisponible("espn : panne simulée")

    fixtures = build.charger_fixtures()
    d = construire([FootballData(hors_ligne=True, fixtures=fixtures), EnPanne(hors_ligne=True),
                    TheSportsDB(hors_ligne=True, fixtures=fixtures)])
    assert _de(d, "ligue2") and {m["source"] for m in _de(d, "ligue2")} == {"thesportsdb"}


def test_annees_demandees():
    f = ESPN()
    f.maintenant = MAINTENANT                      # décembre 2026 : résultats depuis juin 2026, puis 2027
    assert f._annees(183) == [2026, 2027]
    f.maintenant = MAINTENANT.replace(month=3)     # mars 2026 : il faut aussi la fin de 2025
    assert f._annees(183) == [2025, 2026, 2027]
